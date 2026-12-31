"""Regression tests for the defects that the audit AUD-0001 found in the changes of December 2026."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import ExclusionKind, NodeKind
from groundcontrol.retrieval.semantic import RAGService
from groundcontrol.services.approval_review import ChangeKind, ReviewItem, summarize
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.project_settings import SettingChange, change_project_settings
from groundcontrol.storage import file_state
from groundcontrol.storage.chapters import ChapterRow, ChapterSearchIndex
from groundcontrol.storage.repository import SpecRepository
from tests.test_neighbor_review import NEEDS, conflict, create, decide, restate, shop, status  # noqa: F401
from tests.test_rag_and_ops import _FakeGeminiEmbeddingProvider


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Audit")
    eng.create_node(node_id="S1", kind=NodeKind.spec, title="One")
    return eng


def cli(eng: GroundControlEngine, *args: str) -> tuple[int, dict]:
    result = CliRunner().invoke(app, ["-p", str(eng.repo.project_root), *args])
    assert result.exception is None or isinstance(result.exception, SystemExit), result.exception
    return result.exit_code, json.loads(result.stdout)


# --- Records that change while they are read ---


def test_a_record_deleted_during_the_reading_does_not_hide_the_others(tmp_path, monkeypatch):
    for name in ("a", "b", "c"):
        (tmp_path / f"{name}.json").write_text(name, encoding="utf-8")

    def read(path: Path) -> str:
        if path.name == "b.json":
            path.unlink(missing_ok=True)
        return path.read_text(encoding="utf-8")

    assert file_state.RecordTexts().read(tmp_path, read) == [("a.json", "a"), ("c.json", "c")]

    class Vanished:
        name = "b.json"

        def stat(self):
            raise FileNotFoundError

        def is_file(self):
            return True

    class Listing(list):
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

    kept = list(os.scandir(tmp_path))
    monkeypatch.setattr(file_state.os, "scandir", lambda _: Listing([kept[0], Vanished(), kept[1]]))
    assert [name for name, _ in file_state._files(tmp_path, "*.json")] == ["a.json", "c.json"]


def test_the_state_of_the_project_waits_for_a_binding_that_is_being_replaced(engine, monkeypatch):
    (engine.repo.project_root / "pkg.py").write_text("def foo():\n    return 1\n", encoding="utf-8")
    engine.bindings.register_binding("S1", "pkg.py", "foo")
    original, refused = Path.read_text, []

    def busy(self, *args, **options):
        if self.parent.name == "bindings" and not refused:
            refused.append(self)
            raise PermissionError("in use")
        return original(self, *args, **options)

    monkeypatch.setattr(Path, "read_text", busy)
    repo = SpecRepository(engine.repo.project_root)
    assert repo.compute_state_token() and refused


def test_a_damaged_chapter_index_is_built_again_for_the_vectors(tmp_path):
    index = ChapterSearchIndex(tmp_path / "chapters.db")
    index.path.write_bytes(b"not a database" * 100)
    row = ChapterRow("wiki/a.md", "a", "A", "A", 1, 2, 3, "gist", "body")
    assert index.rows("v1", lambda: [row]) == [row]


def test_simultaneous_changes_of_the_settings_are_all_kept(engine):
    root = engine.repo.project_root

    def add(number: int) -> None:
        eng = GroundControlEngine(root)
        eng.exclusions.add_rule(
            kind=ExclusionKind.path_glob, pattern=f"gen{number}/**", reason="Generated", bypass_approval=True
        )

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(add, range(16)))
    rules = engine.exclusions.list_rules()
    assert len({rule.id for rule in rules}) == len({rule.pattern for rule in rules}) == 16


def test_a_setting_and_an_exclusion_changed_together_are_both_kept(engine, monkeypatch):
    repo = engine.repo
    original = SpecRepository.save_config
    others = []

    def save(self, config):
        if not others:
            others.append(pool.submit(_exclude, repo.project_root))
            with pytest.raises(TimeoutError):
                others[0].result(timeout=0.5)
        return original(self, config)

    monkeypatch.setattr(SpecRepository, "save_config", save)
    with ThreadPoolExecutor(1) as pool:
        limit = repo.load_config().testing.timeout_seconds
        change_project_settings(repo, [SettingChange("testing.timeout_seconds", limit, limit + 1)])
        others[0].result(timeout=20)
    config = repo.load_config()
    assert config.testing.timeout_seconds == limit + 1 and len(config.exclusions) == 1


def _exclude(root: Path) -> None:
    GroundControlEngine(root).exclusions.add_rule(
        kind=ExclusionKind.path_glob, pattern="gen/**", reason="Generated", bypass_approval=True
    )


def test_simultaneous_versions_of_a_flow_are_all_kept(engine):
    node = {"id": "n1", "label": "One", "spec_ids": ["S1"]}
    flow = engine.create_flow("Flow", [node], [])
    root = engine.repo.project_root
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: GroundControlEngine(root).sync_flow(flow.id, [node], []), range(8)))
    versions = [version.version for version in engine.repo.get_flow(flow.id).versions]
    assert versions == list(range(1, 10))


# --- Coverage and exclusions ---


def test_an_inline_directive_counts_whatever_its_letters_and_first_bytes(engine):
    root = engine.repo.project_root
    text = "# GroundControl: ignore-file\nLIMIT = 1\ndef foo():\n    return 1\n"
    (root / "src").mkdir(exist_ok=True)
    (root / "src/tool.py").write_text(text, encoding="utf-8-sig")
    config = engine.repo.load_config()
    config.required_coverage_paths = ["src"]
    engine.repo.save_config(config)
    answers = {result.path: result.answer for result in engine.behavior.results()}
    assert answers["src/tool.py"] == "not_behavior"
    assert engine.bind_module("S1", "src/tool.py") == []


def test_a_rule_for_a_path_with_brackets_matches_that_path(engine):
    path = "app/[id]/page.dat"
    engine.exclusions.add_rule(
        kind=ExclusionKind.path_glob, pattern=path, reason="Sample", bypass_approval=True
    )
    assert engine.exclusions.matches_path(path, scope="coverage")


def test_the_preview_counts_python_files_outside_the_required_folders(engine):
    root = engine.repo.project_root
    (root / "tools").mkdir()
    (root / "tools/make.py").write_text("X = 1\n", encoding="utf-8")
    rule = engine.exclusions.add_rule(
        kind=ExclusionKind.path_glob, pattern="tools/**", reason="Local tools", bypass_approval=True
    )["rule"]["id"]
    assert engine.preview_exclusions()["rule_match_counts"][rule]["files"] == 1


def test_a_match_statement_with_only_definitions_runs_nothing(engine):
    root = engine.repo.project_root
    source = "import sys\nmatch sys.platform:\n    case 'x':\n        def foo():\n            return {}\n"
    found = []
    for value in (1, 2):
        (root / "pkg.py").write_text(source.format(value), encoding="utf-8")
        found.append([s for s in engine.bindings.discover_file_symbols("pkg.py") if s["kind"] == "values"])
    assert found == [[], []]
    (root / "pkg.py").write_text(source.format(1) + "    case _:\n        LIMIT = 3\n", encoding="utf-8")
    assert any(s["name"] == "LIMIT" for s in engine.bindings.discover_file_symbols("pkg.py"))


# --- Governance ---


def test_a_batch_cannot_solve_a_conflict_without_the_user(shop):  # noqa: F811
    request = conflict(shop)
    shop.approvals.approve(request, selected_option="change_existing", selected_ids=["S001"], note="Only above 50.")
    change = [{"op": "node.update", "id": "S001", "patch": {"title": "Receipts above 50 euros"}}]
    preview = shop.apply_batch(change, dry_run=True)
    assert preview["requires_approval"]
    result = shop.apply_batch(change)
    if result["status"] == "review_required":
        decide(shop, "S001")
        result = shop.apply_batch(change)
    assert result["status"] == "pending_approval" and shop.get_node("S001").title == NEEDS
    trigger = shop.approvals.get_request(result["approval_id"]).trigger
    assert trigger.policy_source == "S002" and "conflict with S002" in trigger.reason


def test_a_held_text_survives_a_change_that_arrived_meanwhile(shop):  # noqa: F811
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    restate(shop, "S002", "Refunds SHALL be paid in two days")
    held = shop.repo.get_review("S002").held
    node = shop.repo.get_node("S002")
    node.revision += 1
    shop.repo.save_node(node)
    with pytest.raises(ValueError, match="Revision conflict"):
        decide(shop, "S002", S001="distinct")
    assert shop.repo.get_review("S002").held == held


def test_the_summary_of_a_request_names_the_status():
    item = ReviewItem(ChangeKind.edited, "status", "Status", "active", "deprecated", single=True)
    assert summarize([item]) == "Status edited; nothing removed"


# --- Search ---


def test_a_changed_policy_reaches_the_index_although_its_text_is_the_same(engine):
    rag = RAGService(engine.repo, _FakeGeminiEmbeddingProvider())
    rag.rebuild_index()
    engine.update_node("S1", {"policy": {"mode": "approval_required", "reason": "Core"}})
    rag.rebuild_index()
    found = rag.semantic_search("One", policy="approval_required", entity_type="node")["items"]
    assert [item["id"] for item in found] == ["S1"]


def test_a_long_specification_counts_once_in_a_search_by_meaning(engine):
    config = engine.repo.load_config()
    config.embedding.chunk_size, config.embedding.chunk_overlap = 120, 10
    engine.repo.save_config(config)
    engine.create_node(node_id="S2", kind=NodeKind.spec, title="Lean", payload={"intent": "lean proof. " * 60})
    rag = RAGService(engine.repo, _FakeGeminiEmbeddingProvider())
    rag.rebuild_index()
    found = rag.semantic_search("lean proof", entity_type="node", limit=5)["items"]
    assert [item["id"] for item in found] == ["S2", "S1"]
    hybrid = rag.hybrid_search("lean proof", lexical_results=[], entity_type="node")["items"]
    assert [len(item["sources"]) for item in hybrid] == [1, 1]


# --- Commands ---


def test_json_from_another_program_is_read_as_utf8_with_or_without_a_mark(engine, tmp_path):
    patch = json.dumps({"title": "Perché"}, ensure_ascii=False)
    command = [sys.executable, "-m", "groundcontrol.cli.app", "-p", str(engine.repo.project_root), "node", "update", "S1"]
    done = subprocess.run(command, input=patch.encode("utf-8-sig"), capture_output=True)
    assert done.returncode == 0, done.stdout
    assert engine.repo.get_node("S1").title == "Perché"
    file = tmp_path / "patch.json"
    file.write_text(json.dumps({"title": "Two"}), encoding="utf-8-sig")
    assert cli(engine, "node", "update", "S1", "--file", str(file))[0] == 0
    text = tmp_path / "chapter.md"
    text.write_text("Some words.", encoding="utf-8-sig")
    assert cli(engine, "wiki", "write", "notes", "First", "--file", str(text))[0] == 0
    assert engine.repo.get_guide("notes").chapters[0].body == "Some words."


@pytest.mark.parametrize(
    "arguments",
    [
        ("search", "one", "--mode", "nope"),
        ("wiki", "query", "one", "--mode", "nope"),
        ("tree", "--kind", "nope"),
        ("tree", "--root", "NOPE"),
        ("formal", "list", "--kind", "nope"),
        ("render", "--output", "."),
    ],
)
def test_a_command_refuses_a_value_that_it_does_not_know(engine, arguments):
    code, answer = cli(engine, *arguments)
    assert code in (1, 2) and not answer["ok"] and answer["data"]["message"]
