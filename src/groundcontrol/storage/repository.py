"""File-backed authoritative storage under `.spec/` with atomic writes."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from groundcontrol.config.project.behavior import holds_secrets
from groundcontrol.ir.flows import ProjectFlowRecord
from groundcontrol.ir.models import (
    ApprovalRequest,
    BindingRecord,
    InstructionRecord,
    Lockfile,
    NeighborReview,
    NotificationEvent,
    ProjectConfig,
    RunRecord,
    SpecEdge,
    SpecNode,
    TaskRecord,
    UiPreferences,
    WorkflowDefinition,
)
from groundcontrol.ir.wiki import Guide
from groundcontrol.storage.canonical import canonical_dumps
from groundcontrol.storage.index import SearchIndex

SKILL_FOLDERS = {"agents": ".agents/skills", "claude": ".claude/skills"}

ModelT = TypeVar("ModelT", bound=BaseModel)

_UNSAFE_ID = re.compile(r'^$|^\.|[<>:"/\\|?*\x00-\x1f]|[. ]$')

_BINDING_OBSERVED_FIELDS = (
    "status",
    "source_hash",
    "ast_hash",
    "signature_hash",
    "line_start",
    "line_end",
    "candidates",
)


@lru_cache(maxsize=8)
def _bound_files(folder: Path, _state: str) -> tuple[str, ...]:
    """Read which files the bindings name, only when a binding has changed."""
    found = {json.loads(path.read_text(encoding="utf-8")).get("path", "") for path in folder.glob("*.json")}
    return tuple(sorted(path for path in found if path and not holds_secrets(path)))


class SpecRepository:
    """Manages authoritative JSON files in `<project_root>/.spec/`."""

    COLLECTIONS = (
        "nodes",
        "edges",
        "bindings",
        "reviews",
        "instructions",
        "workflows",
        "tasks",
        "approvals",
        "notifications",
        "runs",
    )

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()
        self.spec_dir = self.project_root / ".spec"
        self.cache_dir = self.spec_dir / "cache"
        self._index: SearchIndex | None = None
        self._lock = threading.local()

    @property
    def is_initialized(self) -> bool:
        return (self.spec_dir / "config.json").is_file()

    def has_fts_index(self) -> bool:
        return (self.cache_dir / "index.db").is_file()

    def has_vector_index(self) -> bool:
        return (self.cache_dir / "vectors.db").is_file()

    def vector_db_path(self) -> Path:
        return self.cache_dir / "vectors.db"

    @property
    def index(self) -> SearchIndex:
        if self._index is None:
            try:
                self._index = SearchIndex(self.cache_dir / "index.db")
            except sqlite3.OperationalError:
                raise
            except sqlite3.DatabaseError:
                self._replace_damaged_index()
                self.rebuild_index()
        return self._index

    def _replace_damaged_index(self) -> None:
        """Start again from an empty index: all of its content comes from the JSON records."""
        path = self.cache_dir / "index.db"
        path.unlink(missing_ok=True)
        self._index = SearchIndex(path)

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        """Serialize a read followed by a write across threads and processes. Nested use is allowed."""
        if getattr(self._lock, "held", False):
            yield
            return
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self.cache_dir / "write.lock"
        with closing(sqlite3.connect(path, timeout=30, isolation_level=None)) as db:
            # The operating system releases this lock even if the process is killed.
            db.execute("BEGIN EXCLUSIVE")
            self._lock.held = True
            try:
                yield
            finally:
                self._lock.held = False

    def resolve_project_path(self, rel_path: str) -> Path | None:
        """Resolve a relative path strictly inside `project_root` (anti path-traversal)."""
        candidate = (self.project_root / rel_path).resolve()
        try:
            candidate.relative_to(self.project_root)
        except ValueError:
            return None
        return candidate

    def formal_root(self) -> Path | None:
        cfg = self.load_config()
        return self.resolve_project_path(cfg.formal_dir)

    def has_lakefile(self) -> bool:
        root = self.formal_root()
        if root is None or not root.is_dir():
            return False
        return (root / "lakefile.toml").is_file() or (root / "lakefile.lean").is_file()

    def read_lean_toolchain(self) -> str:
        root = self.formal_root()
        if root is None:
            return "Not configured"
        tc = root / "lean-toolchain"
        return tc.read_text(encoding="utf-8").strip() if tc.is_file() else "Not configured"

    def list_formal_files(self) -> list[Path]:
        root = self.formal_root()
        if root is None or not root.is_dir():
            return []
        return sorted(
            p
            for p in root.rglob("*.lean")
            if not any(part.startswith(".") for part in p.relative_to(root).parts)
        )

    def list_markdown_docs(self) -> list[Path]:
        """List repository Markdown documentation files inside `project_root`, honoring search exclusions."""
        from groundcontrol.ir.models import ExclusionScope
        from groundcontrol.services.exclusions import ExclusionService

        exclusions = ExclusionService(self)
        rules = exclusions.list_rules()
        candidates: list[Path] = list(sorted(self.project_root.glob("*.md")))
        docs_dir = self.resolve_project_path(self.load_config().docs_dir)
        if docs_dir is not None and docs_dir.is_dir():
            candidates.extend(sorted(docs_dir.rglob("*.md")))
        unique_paths = list(dict.fromkeys(path.resolve() for path in candidates if path.is_file()))
        return [
            path
            for path in unique_paths
            if exclusions.matches_path(
                self.relative_posix(path), scope=ExclusionScope.search, rules=rules
            )
            is None
        ]

    def search_sources_state(self) -> str:
        """Identify the state of every file that the search by meaning reads, without reading them."""
        folders = [self.spec_dir / name for name in ("nodes", "instructions", "workflows")]
        paths = [path for folder in folders for path in sorted(folder.glob("*.json"))]
        digest = hashlib.sha256()
        for path in [*paths, *self.list_markdown_docs()]:
            stat = path.stat()
            digest.update(f"{path}:{stat.st_mtime_ns}:{stat.st_size};".encode())
        return digest.hexdigest()

    def relative_posix(self, path: Path) -> str:
        return path.resolve().relative_to(self.project_root).as_posix()

    def ensure_dirs(self) -> None:
        self.spec_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        for col in self.COLLECTIONS:
            (self.spec_dir / col).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def replace_file(source: Path, target: Path) -> None:
        """Move a file over another one, waiting briefly while Windows has the target open."""
        for delay in (0.01, 0.02, 0.04, 0.08, 0.16):
            try:
                source.replace(target)
                return
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in {5, 32, 33}:
                    raise
                time.sleep(delay)
        source.replace(target)

    def _atomic_write_text(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
            self.replace_file(Path(tmp_name), path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def _item_path(self, collection: str, item_id: str) -> Path | None:
        """Return the file of a record, or None when its ID could name a file elsewhere."""
        if _UNSAFE_ID.search(item_id):
            return None
        return self.spec_dir / collection / f"{item_id}.json"

    @staticmethod
    def _read_json(path: Path) -> Any:
        """Read a record, waiting briefly while Windows replaces its file."""
        for delay in (0.01, 0.02, 0.04):
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except PermissionError:
                time.sleep(delay)
        return json.loads(path.read_text(encoding="utf-8"))

    def _save_model(self, path: Path | None, model: BaseModel) -> None:
        if path is None:
            raise ValueError(f"Invalid ID '{getattr(model, 'id', '')}': it cannot be used as a file name.")
        data = model.model_dump(mode="json")
        rendered = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        self._atomic_write_text(path, rendered)

    def _load_model(self, path: Path | None, model_cls: type[ModelT]) -> ModelT | None:
        if path is None or not path.is_file():
            return None
        return model_cls.model_validate(self._read_json(path))

    def _list_collection(self, name: str, model_cls: type[ModelT]) -> list[ModelT]:
        folder = self.spec_dir / name
        if not folder.is_dir():
            return []
        return [
            model_cls.model_validate(self._read_json(path))
            for path in sorted(folder.glob("*.json"))
            if not path.name.startswith(".")
        ]

    def _delete_item(self, collection: str, item_id: str) -> bool:
        path = self._item_path(collection, item_id)
        if path is not None and path.is_file():
            path.unlink()
            return True
        return False

    def _next_id(self, collection: str, prefix: str) -> str:
        folder = self.spec_dir / collection
        highest = 0
        if folder.is_dir():
            for path in folder.glob(f"{prefix}*.json"):
                suffix = path.stem[len(prefix) :].lstrip("-")
                if suffix.isdigit():
                    highest = max(highest, int(suffix))
        return f"{prefix}{highest + 1:03d}"

    # --- Config & Lockfile ---

    def load_config(self) -> ProjectConfig:
        cfg = self._load_model(self.spec_dir / "config.json", ProjectConfig)
        return cfg if cfg is not None else ProjectConfig(project_name=self.project_root.name)

    def save_config(self, config: ProjectConfig) -> None:
        self.ensure_dirs()
        self._save_model(self.spec_dir / "config.json", config)

    def load_lockfile(self) -> Lockfile:
        lock = self._load_model(self.spec_dir / "spec.lock", Lockfile)
        return lock if lock is not None else Lockfile()

    def save_lockfile(self, lockfile: Lockfile) -> None:
        self.ensure_dirs()
        self._save_model(self.spec_dir / "spec.lock", lockfile)

    @property
    def ui_preferences_path(self) -> Path:
        return self.cache_dir / "ui_preferences.json"

    def load_ui_preferences(self) -> UiPreferences:
        """Load persistent local dashboard preferences, falling back safely on missing/corrupt data."""
        path = self.ui_preferences_path
        if not path.is_file():
            return UiPreferences()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return UiPreferences.model_validate(raw)
        except Exception:
            return UiPreferences()

    def save_ui_preferences(self, prefs: UiPreferences) -> None:
        """Persist dashboard viewing preferences atomically inside `.spec/cache/`."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._save_model(self.ui_preferences_path, prefs)

    # --- Nodes ---

    def next_node_id(self, prefix: str = "S") -> str:
        return self._next_id("nodes", prefix)

    def list_nodes(self) -> list[SpecNode]:
        return self._list_collection("nodes", SpecNode)

    def get_node(self, node_id: str) -> SpecNode | None:
        return self._load_model(self._item_path("nodes", node_id), SpecNode)

    def save_node(self, node: SpecNode) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("nodes", node.id), node)

    def delete_node(self, node_id: str) -> bool:
        return self._delete_item("nodes", node_id)

    # --- Edges ---

    def next_edge_id(self) -> str:
        return self._next_id("edges", "E")

    def list_edges(self) -> list[SpecEdge]:
        return self._list_collection("edges", SpecEdge)

    def get_edge(self, edge_id: str) -> SpecEdge | None:
        return self._load_model(self._item_path("edges", edge_id), SpecEdge)

    def save_edge(self, edge: SpecEdge) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("edges", edge.id), edge)

    def delete_edge(self, edge_id: str) -> bool:
        return self._delete_item("edges", edge_id)

    # --- Bindings ---

    def next_binding_id(self) -> str:
        return self._next_id("bindings", "B")

    def list_bindings(self) -> list[BindingRecord]:
        return self._list_collection("bindings", BindingRecord)

    def get_binding(self, binding_id: str) -> BindingRecord | None:
        return self._load_model(self._item_path("bindings", binding_id), BindingRecord)

    def save_binding(self, binding: BindingRecord) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("bindings", binding.id), binding)

    def delete_binding(self, binding_id: str) -> bool:
        return self._delete_item("bindings", binding_id)

    # --- Neighbor reviews ---

    def list_reviews(self) -> list[NeighborReview]:
        return self._list_collection("reviews", NeighborReview)

    def get_review(self, spec_id: str) -> NeighborReview | None:
        return self._load_model(self._item_path("reviews", spec_id), NeighborReview)

    def save_review(self, review: NeighborReview) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("reviews", review.id), review)

    def delete_review(self, spec_id: str) -> bool:
        return self._delete_item("reviews", spec_id)

    # --- Instructions ---

    def next_instruction_id(self) -> str:
        return self._next_id("instructions", "I")

    def list_instructions(self) -> list[InstructionRecord]:
        return self._list_collection("instructions", InstructionRecord)

    def get_instruction(self, inst_id: str) -> InstructionRecord | None:
        return self._load_model(
            self._item_path("instructions", inst_id), InstructionRecord
        )

    def save_instruction(self, inst: InstructionRecord) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("instructions", inst.id), inst)

    # --- Agent Workflows & Legacy Tasks ---

    def list_workflows(self) -> list[WorkflowDefinition]:
        return self._list_collection("workflows", WorkflowDefinition)

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition | None:
        return self._load_model(
            self._item_path("workflows", workflow_id), WorkflowDefinition
        )

    def save_workflow(self, workflow: WorkflowDefinition) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("workflows", workflow.id), workflow)

    def next_task_id(self) -> str:
        return self._next_id("tasks", "TSK-")

    def list_tasks(self) -> list[TaskRecord]:
        return self._list_collection("tasks", TaskRecord)

    def get_task(self, task_id: str) -> TaskRecord | None:
        return self._load_model(self._item_path("tasks", task_id), TaskRecord)

    def save_task(self, task: TaskRecord) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("tasks", task.id), task)

    # --- Approvals & Notifications ---

    def next_approval_id(self) -> str:
        return self._next_id("approvals", "APR-")

    def list_approvals(self) -> list[ApprovalRequest]:
        items = self._list_collection("approvals", ApprovalRequest)
        return sorted(items, key=lambda a: a.created_at, reverse=True)

    def get_approval(self, approval_id: str) -> ApprovalRequest | None:
        return self._load_model(
            self._item_path("approvals", approval_id), ApprovalRequest
        )

    def save_approval(self, approval: ApprovalRequest) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("approvals", approval.id), approval)

    def next_notification_id(self) -> str:
        return self._next_id("notifications", "NTF-")

    def list_notifications(self) -> list[NotificationEvent]:
        items = self._list_collection("notifications", NotificationEvent)
        return sorted(items, key=lambda n: n.created_at, reverse=True)

    def get_notification(self, notification_id: str) -> NotificationEvent | None:
        return self._load_model(
            self._item_path("notifications", notification_id), NotificationEvent
        )

    def save_notification(self, notif: NotificationEvent) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("notifications", notif.id), notif)

    # --- Runs ---

    def next_run_id(self) -> str:
        return self._next_id("runs", "R")

    def list_runs(self) -> list[RunRecord]:
        items = self._list_collection("runs", RunRecord)
        return sorted(items, key=lambda r: r.timestamp, reverse=True)

    def get_run(self, run_id: str) -> RunRecord | None:
        return self._load_model(self._item_path("runs", run_id), RunRecord)

    def save_run(self, run: RunRecord) -> None:
        self.ensure_dirs()
        self._save_model(self._item_path("runs", run.id), run)

    # --- Project Flows (excluded from compute_snapshot, tracked in compute_state_token) ---

    def _flows_dir(self) -> Path:
        return self.spec_dir / "flows"

    def next_flow_id(self) -> str:
        """Return the next zero-padded `FLW-####` identifier."""
        folder = self._flows_dir()
        max_num = 0
        if folder.is_dir():
            for path in folder.glob("FLW-*.json"):
                suffix = path.stem.split("-", 1)[-1]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
        return f"FLW-{max_num + 1:04d}"

    def list_flows(self) -> list[ProjectFlowRecord]:
        """List all canonical Project Flow records sorted by ID."""
        folder = self._flows_dir()
        if not folder.is_dir():
            return []
        items: list[ProjectFlowRecord] = []
        for path in sorted(folder.glob("*.json")):
            loaded = self._load_model(path, ProjectFlowRecord)
            if loaded is not None:
                items.append(loaded)
        return items

    def get_flow(self, flow_id: str) -> ProjectFlowRecord | None:
        """Load one Project Flow record by ID if present."""
        return self._load_model(self._item_path("flows", flow_id), ProjectFlowRecord)

    def save_flow(self, flow: ProjectFlowRecord) -> None:
        """Persist a Project Flow record atomically under `.spec/flows/`."""
        folder = self._flows_dir()
        folder.mkdir(parents=True, exist_ok=True)
        self._save_model(self._item_path("flows", flow.id), flow)

    def delete_flow(self, flow_id: str) -> bool:
        """Delete a Project Flow JSON file if it exists."""
        return self._delete_item("flows", flow_id)

    # --- Wiki guides (outside the snapshot: they do not change the specifications) ---

    def list_guides(self) -> list[Guide]:
        return self._list_collection("wiki", Guide)

    def get_guide(self, guide_id: str) -> Guide | None:
        return self._load_model(self._item_path("wiki", guide_id), Guide)

    def save_guide(self, guide: Guide) -> None:
        self._save_model(self._item_path("wiki", guide.id), guide)

    def delete_guide(self, guide_id: str) -> bool:
        return self._delete_item("wiki", guide_id)

    # --- Index & Snapshot ---

    def rebuild_index(self) -> int:
        if not self.is_initialized:
            return 0
        docs: list[dict[str, str]] = []
        cfg = self.load_config()
        docs_root = self.resolve_project_path(cfg.docs_dir)
        if docs_root is not None:
            summaries_dir = docs_root / "wiki" / "summaries"
            if summaries_dir.is_dir():
                for md_file in sorted(summaries_dir.glob("*.md")):
                    text = md_file.read_text(encoding="utf-8", errors="replace")
                    title = md_file.stem.replace("-", " ").title()
                    for line in text.splitlines():
                        if line.startswith("# "):
                            title = line[2:].strip()
                            break
                    rel = self.relative_posix(md_file)
                    docs.append(
                        {
                            "id": f"DOC:{rel}",
                            "kind": "summaries",
                            "scope": rel,
                            "title": title,
                            "body": text,
                        }
                    )
        records = (self.list_nodes(), self.list_instructions(), self.list_workflows(), self.list_tasks())
        try:
            return self.index.rebuild(*records, documents=docs)
        except sqlite3.OperationalError:
            raise
        except sqlite3.DatabaseError:
            self._replace_damaged_index()
            return self.index.rebuild(*records, documents=docs)

    def _verification_files(self, *, declared: bool = True) -> list[Path]:
        cfg = self.load_config()
        roots = {self.project_root, self.resolve_project_path(cfg.testing.cwd) or self.project_root}
        paths = set()
        for root in roots:
            for name in ("tests", "test"):
                paths.update((root / name).rglob("*.py"))
            for pattern in ("test_*.py", "*_test.py", "conftest.py", "pytest.ini", ".pytest.ini",
                            "tox.ini", "setup.cfg", "pyproject.toml", "*.lock", "requirements*.txt",
                            "formal/lean-toolchain", "formal/lake-manifest.json", "formal/lakefile.toml"):
                paths.update(root.glob(pattern))
        for node in self.list_nodes() if declared else ():
            if node.kind.value == "test" and node.payload.get("path"):
                paths.add(self.resolve_project_path(str(node.payload["path"])))
        return sorted(p for p in paths if p and p.is_file() and p.resolve().is_relative_to(self.project_root))

    @staticmethod
    def _portable_text(path: Path) -> bytes:
        """Hash text as stored by Git irrespective of checkout line endings."""
        return path.read_bytes().replace(b"\r\n", b"\n")

    def file_digest(self, path: Path) -> str:
        """Fingerprint one project file independently of its checkout line endings."""
        return hashlib.sha256(self._portable_text(path)).hexdigest()

    def verification_digest(self) -> str:
        """Fingerprint test inputs independently of the semantic snapshot."""
        digest = hashlib.sha256(canonical_dumps(self.load_config().testing.model_dump()).encode())
        for path in self._verification_files():
            digest.update(self.relative_posix(path).encode() + b"\0")
            digest.update(hashlib.sha256(self._portable_text(path)).digest())
        return digest.hexdigest()

    def compute_snapshot(self) -> str:
        """Compute deterministic semantic snapshot digest of authoritative specs & bound files."""
        hasher = hashlib.sha256()
        hasher.update(b"gc-snapshot-v1\0")

        config_path = self.spec_dir / "config.json"
        if config_path.is_file():
            hasher.update(b"config:")
            hasher.update(
                canonical_dumps(json.loads(config_path.read_text(encoding="utf-8"))).encode()
            )

        for col in ("nodes", "edges", "bindings", "instructions", "workflows"):
            folder = self.spec_dir / col
            if not folder.is_dir():
                continue
            for path in sorted(folder.glob("*.json")):
                raw = json.loads(path.read_text(encoding="utf-8"))
                raw.pop("updated_at", None)
                raw.pop("created_at", None)
                if col == "bindings":
                    for obs_key in _BINDING_OBSERVED_FIELDS:
                        raw.pop(obs_key, None)
                hasher.update(f"{col}/{path.name}:".encode())
                hasher.update(canonical_dumps(raw).encode())

        seen_paths: set[Path] = set()
        for binding in self.list_bindings():
            target = self.resolve_project_path(binding.path)
            if holds_secrets(binding.path):
                continue
            if target is not None and target.is_file() and target not in seen_paths:
                seen_paths.add(target)
                hasher.update(f"src:{binding.path}:".encode())
                hasher.update(self._portable_text(target))

        for lean_file in self.list_formal_files():
            hasher.update(f"lean:{self.relative_posix(lean_file)}:".encode())
            hasher.update(self._portable_text(lean_file))

        return hasher.hexdigest()[:12]

    def _source_files(self, bindings_state: str) -> list[Path]:
        """List the files under the required folders, and those that a binding names elsewhere."""
        found: set[Path] = set()
        for name in self.load_config().required_coverage_paths:
            folder = self.resolve_project_path(name)
            if folder is not None and folder.exists():
                files = [folder] if folder.is_file() else folder.rglob("*")
                found.update(f for f in files if f.suffix != ".pyc" and f.is_file())
        targets = map(self.resolve_project_path, _bound_files(self.spec_dir / "bindings", bindings_state))
        found.update(target for target in targets if target and target.is_file())
        return sorted(found)

    def compute_state_token(self) -> str:
        """Lightweight stat-only change token for UI live-sync (.spec/, Lean, docs, source, index)."""
        hasher = hashlib.sha256()
        if not self.spec_dir.is_dir():
            return "uninitialized"
        bindings_state = ""
        for col in self.COLLECTIONS:
            folder = self.spec_dir / col
            if not folder.is_dir():
                continue
            stats = ((path.name, path.stat()) for path in sorted(folder.glob("*.json")))
            state = "".join(f"{col}/{name}:{st.st_mtime_ns}:{st.st_size};" for name, st in stats)
            hasher.update(state.encode())
            if col == "bindings":
                bindings_state = state
        for fname in ("config.json", "spec.lock"):
            f = self.spec_dir / fname
            if f.is_file():
                st = f.stat()
                hasher.update(f"{fname}:{st.st_mtime_ns}:{st.st_size};".encode())
        for cache_name in ("index.db", "vectors.db"):
            cf = self.cache_dir / cache_name
            if cf.is_file():
                st = cf.stat()
                hasher.update(f"cache/{cache_name}:{st.st_mtime_ns}:{st.st_size};".encode())

        # Track Lean 4 sources, docs/wiki markdown, bound files, and sources under required_coverage_paths
        for lean_file in self.list_formal_files():
            st = lean_file.stat()
            hasher.update(
                f"lean:{self.relative_posix(lean_file)}:{st.st_mtime_ns}:{st.st_size};".encode()
            )
        docs_dir = self.project_root / self.load_config().docs_dir
        md_paths: list[Path] = list(sorted(self.project_root.glob("*.md")))
        if docs_dir.is_dir():
            md_paths.extend(sorted(docs_dir.rglob("*.md")))
        for md_file in md_paths:
            if md_file.is_file():
                st = md_file.stat()
                hasher.update(
                    f"doc:{self.relative_posix(md_file)}:{st.st_mtime_ns}:{st.st_size};".encode()
                )
        for source in self._source_files(bindings_state):
            st = source.stat()
            hasher.update(f"src:{self.relative_posix(source)}:{st.st_mtime_ns}:{st.st_size};".encode())
        for local_db in ("todos/todos.sqlite3", "todos/todos.sqlite3-wal", "audits/audits.sqlite3"):
            db_file = self.spec_dir / local_db
            if db_file.is_file():
                st = db_file.stat()
                hasher.update(f"{local_db}:{st.st_mtime_ns}:{st.st_size};".encode())
        flows_dir = self._flows_dir()
        if flows_dir.is_dir():
            for flow_file in sorted(flows_dir.glob("*.json")):
                st = flow_file.stat()
                hasher.update(f"flows/{flow_file.name}:{st.st_mtime_ns}:{st.st_size};".encode())
        for name in SKILL_FOLDERS.values():
            for base, folders, files in os.walk(self.project_root / name):
                folders.sort()
                for file in sorted(files):
                    st = os.stat(os.path.join(base, file), follow_symlinks=False)
                    hasher.update(f"skill:{base}/{file}:{st.st_mtime_ns}:{st.st_size};".encode())
        for path in self._verification_files(declared=False):
            st = path.stat()
            hasher.update(f"test:{self.relative_posix(path)}:{st.st_mtime_ns}:{st.st_size};".encode())
        return hasher.hexdigest()[:16]
