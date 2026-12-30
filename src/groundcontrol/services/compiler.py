"""Spec Compiler (`spec run`): unified verification pipeline that always runs application tests."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from typing import IO, Any

from groundcontrol.ir.models import (
    BindingStatus,
    CheckStatus,
    Diagnostic,
    LockEntry,
    Lockfile,
    NodeKind,
    NodeStatus,
    ProjectConfig,
    RunRecord,
)
from groundcontrol.ir.spec_schema import (
    SPEC_SCHEMA_VERSION,
    SPEC_STRICT_KINDS,
    audit_node_payload,
)
from groundcontrol.ir.todos import TodoRecord
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.services.binding import BindingService
from groundcontrol.services.complexity import measure_files
from groundcontrol.services.evidence import conformance_evidence
from groundcontrol.services.graph import GraphService
from groundcontrol.services.lean_source import scan_lean_files
from groundcontrol.services.specifications import SpecificationService
from groundcontrol.storage.repository import SpecRepository
from groundcontrol.storage.todos import TodoStore

_PYTEST_EXECUTABLES = frozenset({"pytest", "pytest.exe", "py.test", "py.test.exe"})
_WRAPPER_RUNNERS = frozenset(
    {"uv", "uv.exe", "poetry", "poetry.exe", "pipenv", "pipenv.exe", "pdm", "pdm.exe"}
)


def _basename_lower(arg: str) -> str:
    return arg.replace("\\", "/").rsplit("/", 1)[-1].lower()


def is_pytest_command(cmd: Sequence[str], runner: str = "pytest") -> bool:
    """Return True when `cmd` invokes pytest directly, via `-m pytest`, or via a run wrapper."""
    if not cmd or runner.strip().lower() != "pytest":
        return False
    if _basename_lower(cmd[0]) in _PYTEST_EXECUTABLES:
        return True
    for idx, arg in enumerate(cmd):
        if arg == "-mpytest" or (
            arg == "-m" and idx + 1 < len(cmd) and _basename_lower(cmd[idx + 1]) in _PYTEST_EXECUTABLES
        ):
            return True
    if _basename_lower(cmd[0]) in _WRAPPER_RUNNERS and "run" in cmd[1:]:
        run_idx = list(cmd).index("run", 1)
        return any(_basename_lower(tok) in _PYTEST_EXECUTABLES for tok in cmd[run_idx + 1 :])
    return False


def _configured_junitxml(cmd: Sequence[str], cwd: Path) -> Path | None:
    for idx, arg in enumerate(cmd):
        if arg.startswith("--junitxml="):
            value = arg.split("=", 1)[1]
            return (cwd / value).resolve() if value else None
        if arg == "--junitxml" and idx + 1 < len(cmd):
            return (cwd / cmd[idx + 1]).resolve()
    return None


def _has_junit_family_option(cmd: Sequence[str]) -> bool:
    return any(
        arg.startswith("junit_family=") or arg.startswith("-ojunit_family=") for arg in cmd
    )


def _parse_pytest_summary(output: str) -> dict[str, int]:
    summary = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    for key, pattern in (
        ("passed", r"(\d+)\s+passed"),
        ("failed", r"(\d+)\s+failed"),
        ("skipped", r"(\d+)\s+skipped"),
        ("errors", r"(\d+)\s+error"),
    ):
        matches = re.findall(pattern, output)
        if matches:
            summary[key] = int(matches[-1])
    return summary


def _stop_tree(proc: subprocess.Popen) -> None:
    """Stop a process and its children, such as the pytest that `uv run` started."""
    if hasattr(os, "killpg"):
        os.killpg(proc.pid, 9)
    else:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
    proc.kill()


def _read_output(file: IO[bytes]) -> str:
    file.seek(0)
    return file.read().decode("utf-8", errors="replace").replace("\r\n", "\n")


def _join_output(stdout: str | None, stderr: str | None) -> str:
    return (stdout or "") + ("\n" + stderr if stderr else "")


def _run_captured(cmd: Sequence[str], *, cwd: str, timeout: float) -> subprocess.CompletedProcess[str]:
    """Run a command and return its output as UTF-8 text, whatever the console code page is.

    Files collect the output because a pipe stays open until every grandchild has exited.
    When the time is over, the raised error carries what was printed until then.
    """
    with TemporaryFile() as out, TemporaryFile() as err:
        with subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=err, start_new_session=True) as proc:
            try:
                code = proc.wait(timeout)
            except BaseException as exc:
                _stop_tree(proc)
                if isinstance(exc, subprocess.TimeoutExpired):
                    exc.stdout, exc.stderr = _read_output(out), _read_output(err)
                raise
        return subprocess.CompletedProcess(cmd, code, _read_output(out), _read_output(err))


class SpecCompiler:
    """Runs structure, binding, formal, conformance, and application test checks."""

    def __init__(
        self,
        repo: SpecRepository,
        graph: GraphService,
        bindings: BindingService,
        approvals: ApprovalService,
        *,
        tracked_specs_provider: Callable[[], set[str]] | None = None,
        run_listener: Callable[..., None] | None = None,
        review_diagnostics: Callable[[], list[Diagnostic]] = list,
        behavior_diagnostics: Callable[[], list[Diagnostic]] = list,
    ) -> None:
        self.repo = repo
        self.graph = graph
        self.bindings = bindings
        self.approvals = approvals
        self._tracked_specs_provider = tracked_specs_provider
        self._run_listener = run_listener
        self._review_diagnostics = review_diagnostics
        self._behavior_diagnostics = behavior_diagnostics

    def _tracked_spec_ids(self) -> set[str]:
        if self._tracked_specs_provider is not None:
            return set(self._tracked_specs_provider())
        store = TodoStore(self.repo.project_root)
        if not store.path.exists():
            return set()
        with store.session() as db:
            rows = db.execute(
                "SELECT body FROM records WHERE state IN ('planned', 'failed')"
            ).fetchall()
        tracked: set[str] = set()
        for row in rows:
            todo = TodoRecord.model_validate_json(row["body"])
            for task in todo.plan.tasks:
                if task.status in ("in_progress", "done"):
                    tracked.update(task.spec_ids)
        return tracked

    def _notify_run_listener(
        self, run_id: str, passed: bool, invalidated: list[str], metrics: list[dict]
    ) -> list[Diagnostic]:
        """Hand the finished run to its listener. A failure there never changes the outcome."""
        if self._run_listener is None:
            return []
        try:
            self._run_listener(run_id, passed=passed, invalidated=invalidated, metrics=metrics)
        except Exception as exc:
            return [
                Diagnostic(
                    code="W701",
                    severity="warning",
                    reason="RUN_LISTENER_FAILED",
                    message=f"Changes of {run_id} were not counted for audit reminders: {exc}",
                    suggested_action="Fix the cause; the next passing run counts the same changes.",
                )
            ]
        return []

    def _check_todo_traceability(
        self, cfg: ProjectConfig, invalidated_specs: list[str]
    ) -> list[Diagnostic]:
        """Emit blocking E504 for code, asset, or spec deltas lacking an active Todo task."""
        if not cfg.require_todo_traceability:
            return []
        lock = self.repo.load_lockfile()
        if not lock.verified_run:
            return []
        impacted: dict[str, list[str]] = {}
        for sid in invalidated_specs:
            impacted.setdefault(sid, []).append(
                "code, asset, or bound specification changed since verified run"
            )
        if lock.spec_hashes:
            active_specs = {
                n.id: SpecificationService.node_semantic_hash(n)
                for n in self.repo.list_nodes()
                if (n.kind in SPEC_STRICT_KINDS or n.kind == NodeKind.decision)
                and n.status == NodeStatus.active
            }
            for sid, cur_hash in active_specs.items():
                if lock.spec_hashes.get(sid) != cur_hash:
                    impacted.setdefault(sid, []).append(
                        "specification added or modified since verified run"
                    )
            for sid in lock.spec_hashes:
                if sid not in active_specs:
                    impacted.setdefault(sid, []).append(
                        "specification removed or deactivated since verified run"
                    )
        if not impacted:
            return []
        tracked = self._tracked_spec_ids()
        diags: list[Diagnostic] = []
        for sid in sorted(impacted):
            if sid in tracked:
                continue
            reasons = "; ".join(dict.fromkeys(impacted[sid]))
            diags.append(
                Diagnostic(
                    code="E504",
                    severity="error",
                    reason="UNTRACKED_CODE_OR_SPEC_CHANGE",
                    message=(
                        f"Impacted specification '{sid}' ({reasons}) is not tracked by an "
                        "in_progress or done PlanTask in an open Todo."
                    ),
                    entity_refs=[sid],
                    suggested_action=(
                        f"Declare `spec_ids: ['{sid}']` on a task in an open Todo plan "
                        "(`spec todo plan publish`) and mark it `in_progress` "
                        "(`spec todo plan task-status`)."
                    ),
                )
            )
        return diags

    @staticmethod
    def _review_status(cfg: ProjectConfig, problems: list[Diagnostic]) -> CheckStatus:
        if not cfg.require_neighbor_review:
            return CheckStatus.not_required
        return CheckStatus.failed if problems else CheckStatus.passed

    def run(self, *, check_locked: bool = False) -> RunRecord:
        start_time = time.monotonic()
        cfg = self.repo.load_config()
        snapshot_before = self.repo.compute_snapshot()
        digest = self.repo.verification_digest()
        diagnostics: list[Diagnostic] = []
        checks: dict[str, CheckStatus] = {}

        # 1. Always execute the configured application test suite regardless of IR/Lean state.
        nodes = [n for n in self.repo.list_nodes() if n.kind == NodeKind.test
                 and n.status == NodeStatus.active
                 and n.payload.get("method") in ("differential", "exhaustive")]
        with TemporaryDirectory() as temp:
            report = Path(temp) / "evidence.xml"
            test_status, test_summary, test_cmd, test_output, test_diags = self._run_application_tests(
                cfg, report if nodes else None
            )
            unsupported_runner = any(
                d.reason == "CONFORMANCE_RUNNER_UNSUPPORTED" for d in test_diags
            )
            cwd = self.repo.resolve_project_path(cfg.testing.cwd) or self.repo.project_root
            evidence_report = _configured_junitxml(test_cmd, cwd) or report
            evidence = (
                conformance_evidence(nodes, evidence_report, self.repo.project_root) if nodes else []
            )
        checks["application_tests"] = test_status
        diagnostics.extend(test_diags)

        # 2. Validate IR structure, references, and acyclic hierarchy.
        struct_status, struct_diags = self._check_structure()
        checks["structure"] = struct_status
        diagnostics.extend(struct_diags)

        # 3. Resolve code bindings, compute fingerprints, and check coverage.
        bind_status, invalidated, bind_diags = self._check_bindings_and_coverage(
            check_locked=check_locked
        )
        checks["bindings"] = bind_status
        diagnostics.extend(bind_diags)
        metrics, complexity_errors = measure_files(self.repo)
        checks["complexity"] = CheckStatus.failed if complexity_errors else CheckStatus.passed
        diagnostics.extend(complexity_errors)

        # 3b. Enforce backward-chaining Todo traceability (E504) when opted in.
        trace_diags = self._check_todo_traceability(cfg, invalidated)
        diagnostics.extend(trace_diags)
        checks["todo_traceability"] = (
            CheckStatus.not_required
            if not cfg.require_todo_traceability
            else (CheckStatus.failed if trace_diags else CheckStatus.passed)
        )

        # 3c. Every new or changed specification has been compared with its neighbors (E507).
        review_diags = self._review_diagnostics()
        diagnostics.extend(review_diags)
        checks["neighbor_review"] = self._review_status(cfg, review_diags)

        # 4. Check formal Lean models & proofs (explicitly distinguishing not_required vs failed).
        lean_build, req_proofs, axiom_policy, lean_diags = self._check_lean(cfg)
        checks["lean_build"] = lean_build
        checks["required_proofs"] = req_proofs
        checks["axiom_policy"] = axiom_policy
        diagnostics.extend(lean_diags)

        # 5. Conformance status (separate from model proofs and application tests).
        diagnostics.extend(evidence)
        checks["conformance"] = (
            CheckStatus.not_configured
            if not nodes
            else CheckStatus.failed
            if evidence or unsupported_runner
            else CheckStatus.passed
        )

        # 6. Verify workspace snapshot did not change during the run.
        snapshot_after = self.repo.compute_snapshot()
        snapshot_stable = snapshot_before == snapshot_after and digest == self.repo.verification_digest()
        if not snapshot_stable:
            diagnostics.append(
                Diagnostic(
                    code="E702",
                    severity="error",
                    reason="SNAPSHOT_CHANGED_DURING_RUN",
                    message=(
                        f"Snapshot or test inputs changed during verification ({snapshot_before} -> {snapshot_after}). "
                        "Lockfile will not be updated."
                    ),
                    suggested_action="Re-run `spec run` once edits settle.",
                )
            )

        required_check_keys = ["structure", "bindings", "application_tests"]
        if cfg.require_lean or lean_build not in (
            CheckStatus.not_required,
            CheckStatus.not_configured,
        ):
            required_check_keys.extend(["lean_build", "required_proofs", "axiom_policy"])

        failing_states = {
            CheckStatus.failed,
            CheckStatus.error,
            CheckStatus.blocked,
            CheckStatus.cancelled,
        }
        if cfg.require_lean:
            failing_states.add(CheckStatus.not_configured)

        has_error_diag = any(d.severity == "error" for d in diagnostics)
        checks_ok = all(checks.get(k) not in failing_states for k in required_check_keys)
        overall_ok = checks_ok and not has_error_diag and snapshot_stable

        duration = round(time.monotonic() - start_time, 3)
        # The ID is taken only now: a run that finished meanwhile must keep its record.
        with self.repo.exclusive():
            run_id = self.repo.next_run_id()
            if overall_ok:
                self._update_lockfile(run_id, snapshot_before, digest)
            record = RunRecord(
                verification_digest=digest,
                id=run_id,
                duration_seconds=duration,
                snapshot=snapshot_before,
                snapshot_after=snapshot_after,
                ok=overall_ok,
                checks=checks,
                diagnostics=diagnostics,
                test_summary=test_summary,
                test_command=test_cmd,
                test_output=test_output[-8000:],
                invalidated=sorted(set(invalidated)),
                lock_updated=overall_ok,
            )
            self.repo.save_run(record)
        if problems := self._notify_run_listener(run_id, overall_ok, invalidated, metrics):
            record.diagnostics.extend(problems)
            self.repo.save_run(record)
        self.approvals.emit_notification(
            kind="run_finished",
            severity="info" if overall_ok else "error",
            title=f"Verification {run_id}: {'PASSED' if overall_ok else 'FAILED'}",
            message=(
                f"Snapshot {snapshot_before} | Tests: {test_summary.get('passed', 0)} passed, "
                f"{test_summary.get('failed', 0)} failed | Diagnostics: {len(record.diagnostics)}"
            ),
            run_id=run_id,
        )
        return record

    def inspect(self) -> dict[str, Any]:
        """Run fast static diagnostics (structure, bindings, coverage, Lean scan) without running tests or updating spec.lock."""
        snapshot = self.repo.compute_snapshot()
        cfg = self.repo.load_config()
        struct_status, struct_diags = self._check_structure()
        bind_status, invalidated, bind_diags = self._check_bindings_and_coverage(
            check_locked=False
        )
        diags: list[Diagnostic] = [*struct_diags, *bind_diags]
        complexity, complexity_errors = measure_files(self.repo)
        diags.extend(complexity_errors)
        trace_diags = self._check_todo_traceability(cfg, invalidated)
        diags.extend(trace_diags)
        review_diags = self._review_diagnostics()
        diags.extend(review_diags)

        # Static Lean scan without invoking external `lake build`
        lean_diags = scan_lean_files(self.repo)
        diags.extend(lean_diags)
        lean_static = (
            CheckStatus.not_required
            if not self.repo.list_formal_files()
            else (CheckStatus.failed if lean_diags else CheckStatus.passed)
        )
        ok = not any(d.severity == "error" for d in diags)
        grounding = self.graph.compute_grounding_report()
        return {
            "ok": ok,
            "snapshot": snapshot,
            "replaces_spec_run": False,
            "complexity": complexity,
            "note": "Static inspection only; run `spec run` for full verification and lockfile updates.",
            "checks": {
                "structure": struct_status.value,
                "bindings": bind_status.value,
                "lean_static": lean_static.value,
                "complexity": "failed" if complexity_errors else "passed",
                "todo_traceability": (
                    "not_required"
                    if not cfg.require_todo_traceability
                    else ("failed" if trace_diags else "passed")
                ),
                "neighbor_review": self._review_status(cfg, review_diags).value,
            },
            "coverage": self.bindings.coverage_summary(),
            "grounding": {
                "spec": grounding["spec_grounding"],
                "formal": grounding["formal_grounding"],
            },
            "invalidated": sorted(set(invalidated)),
            "diagnostics": [d.model_dump(mode="json") for d in diags],
        }

    def _run_application_tests(
        self, cfg: Any, report: Path | None = None
    ) -> tuple[CheckStatus, dict[str, int], list[str], str, list[Diagnostic]]:
        diags: list[Diagnostic] = []
        cmd = list(cfg.testing.command)
        if not cmd:
            diags.append(
                Diagnostic(
                    code="E701",
                    severity="error",
                    reason="REQUIRED_CHECK_NOT_CONFIGURED",
                    message="Application test command is not configured.",
                    suggested_action="Configure `testing.command` in `.spec/config.json`.",
                )
            )
            return CheckStatus.not_configured, {}, [], "", diags

        # Prefer current interpreter when running pytest directly
        if cmd[0] == "pytest":
            cmd = [sys.executable, "-m", "pytest", *cmd[1:]]
        elif cmd[0] == "python":
            cmd = [sys.executable, *cmd[1:]]

        cwd = self.repo.resolve_project_path(cfg.testing.cwd) or self.repo.project_root
        if report is not None:
            if is_pytest_command(cmd, cfg.testing.runner):
                if _configured_junitxml(cmd, cwd) is None:
                    cmd.extend(["--junitxml", str(report)])
                if not _has_junit_family_option(cmd):
                    cmd.extend(["-o", "junit_family=xunit1"])
            else:
                diags.append(
                    Diagnostic(
                        code="E402",
                        severity="error",
                        reason="CONFORMANCE_RUNNER_UNSUPPORTED",
                        message=(
                            f"Conformance evidence requires pytest JUnit XML, but testing.command "
                            f"{cmd!r} (runner={cfg.testing.runner!r}) was not recognized as pytest."
                        ),
                        suggested_action=(
                            "Configure `testing.command` to invoke pytest "
                            "(e.g. `pytest`, `.venv/bin/pytest`, `python -m pytest`, or `uv run pytest`)."
                        ),
                    )
                )
        try:
            proc = _run_captured(cmd, cwd=str(cwd), timeout=cfg.testing.timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            diags.append(
                Diagnostic(
                    code="E703",
                    severity="error",
                    reason="RUNNER_ERROR_OR_TIMEOUT",
                    message=f"Application test runner timed out after {cfg.testing.timeout_seconds}s.",
                    suggested_action="Optimize slow tests or increase `testing.timeout_seconds`.",
                )
            )
            output = _join_output(exc.stdout, exc.stderr) or str(exc)
            return CheckStatus.error, {}, cmd, output, diags
        except OSError as exc:
            diags.append(
                Diagnostic(
                    code="E703",
                    severity="error",
                    reason="RUNNER_ERROR_OR_TIMEOUT",
                    message=f"Failed to launch application test runner: {exc}",
                    suggested_action="Verify test runner binary and environment.",
                )
            )
            return CheckStatus.error, {}, cmd, str(exc), diags

        combined = _join_output(proc.stdout, proc.stderr)
        summary = _parse_pytest_summary(combined)

        # Only pytest uses exit code 5 for "no tests collected"
        if proc.returncode == 5 and is_pytest_command(cmd, cfg.testing.runner):
            if cfg.testing.require_nonempty_suite:
                diags.append(
                    Diagnostic(
                        code="E401",
                        severity="error",
                        reason="APPLICATION_TEST_FAILED",
                        message="Application test suite is empty (0 tests collected).",
                        suggested_action="Add at least one test or set `require_nonempty_suite=false`.",
                    )
                )
                return CheckStatus.failed, summary, cmd, combined, diags
            return CheckStatus.passed, summary, cmd, combined, diags

        if proc.returncode != 0:
            diags.append(
                Diagnostic(
                    code="E401",
                    severity="error",
                    reason="APPLICATION_TEST_FAILED",
                    message=f"Application test suite failed with exit code {proc.returncode}.",
                    suggested_action="Inspect test output and fix failing tests or implementation.",
                )
            )
            return CheckStatus.failed, summary, cmd, combined, diags

        return CheckStatus.passed, summary, cmd, combined, diags

    def _check_structure(self) -> tuple[CheckStatus, list[Diagnostic]]:
        diags: list[Diagnostic] = []
        nodes = {n.id: n for n in self.repo.list_nodes()}
        edges = self.repo.list_edges()

        for edge in edges:
            if edge.source not in nodes or edge.target not in nodes:
                diags.append(
                    Diagnostic(
                        code="E102",
                        severity="error",
                        reason="UNRESOLVED_REFERENCE",
                        message=(
                            f"Edge {edge.id} references missing node(s): "
                            f"{edge.source} -> {edge.target}."
                        ),
                        entity_refs=[edge.id, edge.source, edge.target],
                        suggested_action="Remove the broken edge or create the missing node.",
                    )
                )

        for cycle in self.graph.detect_hierarchy_cycles():
            diags.append(
                Diagnostic(
                    code="E103",
                    severity="error",
                    reason="INVALID_HIERARCHY",
                    message=f"Hierarchy cycle detected in `parent_of` edges: {' -> '.join(cycle)}.",
                    entity_refs=cycle,
                    suggested_action="Break the `parent_of` cycle so specification hierarchy is acyclic.",
                )
            )

        cfg = self.repo.load_config()
        enforce_grounding = bool(cfg.required_coverage_paths)
        for node in sorted(nodes.values(), key=lambda n: n.id):
            if (
                node.kind not in SPEC_STRICT_KINDS and node.kind != NodeKind.decision
            ) or node.status != NodeStatus.active:
                continue
            schema_issues = audit_node_payload(node.kind, node.payload)
            if not schema_issues:
                continue
            has_marker = node.payload.get("spec_schema") == SPEC_SCHEMA_VERSION
            is_blocking = has_marker or cfg.require_sdd_schema
            diags.append(
                Diagnostic(
                    code="E101" if is_blocking else "W101",
                    severity="error" if is_blocking else "warning",
                    reason="INVALID_SCHEMA" if is_blocking else "NON_SDD_SPEC",
                    message=(
                        f"Specification '{node.id}' ({node.kind.value}) violates SDD v1 schema: "
                        + "; ".join(schema_issues)
                    ),
                    entity_refs=[node.id],
                    suggested_action=(
                        f"Run `spec schema --kind {node.kind.value}` and update '{node.id}' with "
                        "`--replace-payload` so it conforms cleanly to SDD v1."
                    ),
                )
            )
        grounding = self.graph.compute_grounding_report()
        for sid in grounding["spec_grounding"]["ungrounded_specs"]:
            diags.append(
                Diagnostic(
                    code="E502",
                    severity="error" if enforce_grounding else "warning",
                    reason="UNGROUNDED_SPECIFICATION",
                    message=(
                        f"Active specification '{sid}' is ungrounded: no resolved code bindings "
                        "and no downward path to a code-bound leaf."
                    ),
                    entity_refs=[sid],
                    suggested_action=(
                        f"Bind code symbols (`spec bind {sid} --path ... --symbol ...`) "
                        f"or connect `{sid}` to a grounded leaf specification."
                    ),
                )
            )
        for sid, names in grounding["spec_grounding"]["specs_naming_code"].items():
            diags.append(
                Diagnostic(
                    code="W509",
                    severity="info",
                    reason="CONCRETE_HIGH_LEVEL_SPEC",
                    message=f"Specification '{sid}' has others below it and names code: {', '.join(names)}.",
                    entity_refs=[sid],
                    suggested_action="Say what must happen, and leave names of files and symbols to lower levels.",
                )
            )
        for fid in grounding["formal_grounding"]["ungrounded_formal"]:
            diags.append(
                Diagnostic(
                    code="E503",
                    severity="error" if enforce_grounding else "warning",
                    reason="UNGROUNDED_FORMAL_ARTIFACT",
                    message=(
                        f"Active Lean 4 artifact '{fid}' is ungrounded: neither formalizes a "
                        "grounded specification nor is used by a grounded formal artifact."
                    ),
                    entity_refs=[fid],
                    suggested_action=(
                        f"Link `{fid}` via `formalizes` to a grounded spec or via `depends_on` "
                        "from a grounded theorem."
                    ),
                )
            )

        status = CheckStatus.failed if any(d.severity == "error" for d in diags) else CheckStatus.passed
        return status, diags

    def _check_bindings_and_coverage(
        self, *, check_locked: bool
    ) -> tuple[CheckStatus, list[str], list[Diagnostic]]:
        diags: list[Diagnostic] = []
        invalidated: list[str] = []
        nodes = {n.id: n for n in self.repo.list_nodes()}
        lock = self.repo.load_lockfile()

        # Bindings of the same file follow each other, so that each file is parsed once.
        for binding in sorted(self.repo.list_bindings(), key=lambda b: (b.path, b.id)):
            if binding.spec_id not in nodes:
                diags.append(
                    Diagnostic(
                        code="E102",
                        severity="error",
                        reason="UNRESOLVED_REFERENCE",
                        message=f"Binding {binding.id} points to missing spec '{binding.spec_id}'.",
                        entity_refs=[binding.id, binding.spec_id],
                    )
                )
                continue

            previous = binding.model_dump(exclude={"updated_at"})
            resolved = self.bindings.resolve_binding(binding)
            if resolved.model_dump(exclude={"updated_at"}) != previous:
                self.repo.save_binding(resolved)

            if resolved.status == BindingStatus.missing:
                diags.append(
                    Diagnostic(
                        code="E205",
                        severity="error",
                        reason="SYMBOL_NOT_FOUND",
                        message=(
                            f"Bound symbol '{resolved.qualified_name}' not found in '{resolved.path}'."
                        ),
                        entity_refs=[resolved.id, resolved.spec_id],
                        location=resolved.path,
                        suggested_action=(
                            "Update candidate binding with `spec bind` or restore symbol. "
                            f"Closest: {', '.join(resolved.candidates) or 'none'}."
                        ),
                    )
                )
                invalidated.append(resolved.spec_id)
                continue

            if resolved.status == BindingStatus.ambiguous:
                diags.append(
                    Diagnostic(
                        code="E206",
                        severity="error",
                        reason="AMBIGUOUS_SYMBOL",
                        message=(
                            f"Symbol '{resolved.qualified_name}' in '{resolved.path}' matched multiple definitions."
                        ),
                        entity_refs=[resolved.id, resolved.spec_id],
                        location=resolved.path,
                    )
                )
                invalidated.append(resolved.spec_id)
                continue

            if resolved.status == BindingStatus.error:
                diags.append(
                    Diagnostic(
                        code="E205",
                        severity="error",
                        reason="SOURCE_UNREADABLE",
                        message=f"'{resolved.path}' cannot be read or parsed, so its symbols were not checked.",
                        entity_refs=[resolved.id, resolved.spec_id],
                        location=resolved.path,
                        suggested_action="Restore readable, valid source encoded as UTF-8.",
                    )
                )
                invalidated.append(resolved.spec_id)
                continue

            # Compare with verified lockfile entry
            spec_node = nodes[resolved.spec_id]
            current_spec_hash = SpecificationService.node_semantic_hash(spec_node)
            prev = lock.entries.get(resolved.id)
            if prev is not None:
                if prev.spec_hash != current_spec_hash:
                    invalidated.append(resolved.spec_id)
                    diags.append(
                        Diagnostic(
                            code="W201",
                            severity="error" if check_locked else "warning",
                            reason="SPEC_CHANGED_SINCE_VERIFIED_RUN",
                            message=f"Specification {resolved.spec_id} changed since last verified run.",
                            entity_refs=[resolved.spec_id, resolved.id],
                        )
                    )
                symbol_changed = any(
                    old and old != new
                    for old, new in (
                        (prev.ast_hash, resolved.ast_hash),
                        (prev.symbol_hash, resolved.source_hash),
                        (prev.signature_hash, resolved.signature_hash),
                    )
                )
                if symbol_changed:
                    invalidated.append(resolved.spec_id)
                    diags.append(
                        Diagnostic(
                            code="W202",
                            severity="error" if check_locked else "warning",
                            reason="SYMBOL_CHANGED_SINCE_VERIFIED_RUN",
                            message=(
                                f"Bound symbol '{resolved.qualified_name}' changed since last verified run."
                            ),
                            entity_refs=[resolved.id, resolved.spec_id],
                            location=resolved.path,
                        )
                    )
            elif lock.verified_run and lock.entries:
                invalidated.append(resolved.spec_id)

        cov = self.bindings.coverage_summary()
        for sym in cov["uncovered_symbols"]:
            diags.append(
                Diagnostic(
                    code="E501",
                    severity="error",
                    reason="REQUIRED_SPEC_COVERAGE_MISSING",
                    message=(
                        f"Required symbol '{sym['qualified_name']}' in '{sym['path']}' has no specification binding."
                    ),
                    location=sym["path"],
                    suggested_action="Create a leaf specification and bind it with `spec bind`.",
                )
            )

        diags.extend(self._behavior_diagnostics())
        status = CheckStatus.failed if any(d.severity == "error" for d in diags) else CheckStatus.passed
        return status, invalidated, diags

    def _check_lean(
        self, cfg: Any
    ) -> tuple[CheckStatus, CheckStatus, CheckStatus, list[Diagnostic]]:
        diags: list[Diagnostic] = []
        formal_nodes = [
            n
            for n in self.repo.list_nodes()
            if n.kind in (NodeKind.formal_model, NodeKind.theorem)
        ]
        formal_root = self.repo.formal_root()
        has_lakefile = self.repo.has_lakefile()

        if not formal_nodes and not has_lakefile and not cfg.require_lean:
            return (
                CheckStatus.not_required,
                CheckStatus.not_required,
                CheckStatus.not_required,
                diags,
            )

        if not has_lakefile:
            if cfg.require_lean:
                diags.append(
                    Diagnostic(
                        code="E701",
                        severity="error",
                        reason="REQUIRED_CHECK_NOT_CONFIGURED",
                        message=f"Lean project not configured under '{cfg.formal_dir}'.",
                        suggested_action="Initialize a Lake project or disable `require_lean`.",
                    )
                )
                return (
                    CheckStatus.not_configured,
                    CheckStatus.blocked,
                    CheckStatus.blocked,
                    diags,
                )
            return (
                CheckStatus.not_configured,
                CheckStatus.not_required,
                CheckStatus.not_required,
                diags,
            )

        lake_bin = shutil.which("lake")
        if lake_bin is None:
            severity = "error" if cfg.require_lean else "warning"
            diags.append(
                Diagnostic(
                    code="E301",
                    severity=severity,
                    reason="LEAN_BUILD_FAILED",
                    message="Lean `lake` executable not found in PATH.",
                    suggested_action="Install Lean 4 / elan toolchain to verify formal models.",
                )
            )
            state = CheckStatus.error if cfg.require_lean else CheckStatus.not_configured
            return state, CheckStatus.blocked, CheckStatus.blocked, diags

        try:
            proc = _run_captured([lake_bin, "build"], cwd=str(formal_root), timeout=300)
        except (OSError, subprocess.TimeoutExpired) as exc:
            diags.append(
                Diagnostic(
                    code="E301",
                    severity="error",
                    reason="LEAN_BUILD_FAILED",
                    message=f"Lake build failed to execute: {exc}",
                )
            )
            return CheckStatus.error, CheckStatus.blocked, CheckStatus.blocked, diags

        if proc.returncode != 0:
            diags.append(
                Diagnostic(
                    code="E301",
                    severity="error",
                    reason="LEAN_BUILD_FAILED",
                    message=(proc.stderr or proc.stdout or "Lake build failed.").strip()[:1000],
                )
            )
            return CheckStatus.failed, CheckStatus.blocked, CheckStatus.blocked, diags

        found = scan_lean_files(self.repo)
        diags.extend(found)
        incomplete = any(d.code == "E302" for d in found)
        # An incomplete proof rests on the axiom `sorryAx`, so it fails both checks.
        return (
            CheckStatus.passed,
            CheckStatus.failed if incomplete else CheckStatus.passed,
            CheckStatus.failed if found else CheckStatus.passed,
            diags,
        )

    def _update_lockfile(self, run_id: str, snapshot: str, digest: str = "") -> None:
        nodes = {n.id: n for n in self.repo.list_nodes()}
        entries: dict[str, LockEntry] = {}
        for binding in self.repo.list_bindings():
            node = nodes.get(binding.spec_id)
            if node is None:
                continue
            entries[binding.id] = LockEntry(
                spec_id=binding.spec_id,
                spec_hash=SpecificationService.node_semantic_hash(node),
                symbol_hash=binding.source_hash,
                ast_hash=binding.ast_hash,
                signature_hash=binding.signature_hash,
            )
        spec_hashes = {
            node.id: SpecificationService.node_semantic_hash(node)
            for node in nodes.values()
            if (node.kind in SPEC_STRICT_KINDS or node.kind == NodeKind.decision)
            and node.status == NodeStatus.active
        }
        lock = Lockfile(
            verification_digest=digest,
            verified_run=run_id,
            verified_snapshot=snapshot,
            entries=entries,
            spec_hashes=spec_hashes,
        )
        self.repo.save_lockfile(lock)
