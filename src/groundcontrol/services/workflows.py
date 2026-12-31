"""Configurable state-machine Workflow Engine with human approval gates and task checkpoints."""

from __future__ import annotations

import ast
from typing import Any

from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalSource,
    ApprovalTrigger,
    BrowserRedEvidence,
    NodeStatus,
    TaskRecord,
    TaskTransitionEvent,
    WorkflowDefinition,
    WorkflowStage,
    WorkflowTransition,
    utc_now,
)
from groundcontrol.ir.spec_schema import SPEC_STRICT_KINDS
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.storage.repository import SpecRepository

BROWSER_RED_INSTRUCTION = (
    "For a frontend-only change, a failing browser scenario is the red evidence. Record it in the "
    "notes of the Todo plan task with `spec todo plan task-status --append-note`: state that the "
    "change is frontend-only and include the scenario, the command, its nonzero exit code and the failure."
)

CLEAN_CODE_REVIEW_PROMPT = (
    "Re-read all code modified in this task as well as recent commits since the last review pass. "
    "Audit both the changed files and the broader repository for opportunities to improve clarity, "
    "readability, cohesion, and maintainability: "
    "(1) Clean Code & Uniformity: verify Clean Code principles (single responsibility, small focused "
    "functions, expressive naming, zero dead code, uniform behavior and error handling) and eliminate "
    "any illogical or inconsistent logic; "
    "(2) Responsibility & Encapsulation (SRP + Law of Demeter): ensure every method belongs to the "
    "class that owns that responsibility, and whenever a class collaborates with another, verify it "
    "uses only the collaborator's public interface without knowing or reaching into its internals; "
    "(3) Architectural Boundaries & Quality Gates: verify the project architecture, configured test "
    "coverage and specification grounding. After refactoring, return to implementation, re-run both "
    "application tests and `spec run`, and confirm the final `spec run` passes on the current snapshot."
)


_REVIEW_WHEN_CHANGED = (
    "When a specification changes too, read its neighbors and answer every one with `spec node review`: "
    "same subject with different behavior is a conflict."
)


_SHARED_CHECKS = (
    "With several Todos or tasks open, run only the tests of the changed code for each, then run the "
    "full checks once for all the ready ones: one passing `spec run` completes every Todo whose tasks are done."
)


def default_workflows() -> list[WorkflowDefinition]:
    """Return built-in starter workflow definitions installed on `spec init`."""
    feature = WorkflowDefinition(
        id="feature",
        revision=4,
        title="Feature Development (Spec -> Lean -> Red Compile -> TDD -> Code -> Verify -> Clean Code Review)",
        description=(
            "Disciplined spec-first, Lean-first, red/green TDD feature workflow ending with a "
            "repository-wide Clean Code and encapsulation review."
        ),
        initial_stage="guidance",
        terminal_stages=["completed", "cancelled"],
        stages={
            "guidance": WorkflowStage(
                title="Guidance & Scope",
                instructions=[
                    "Run `spec guide`, `spec status`, `spec coverage`, `spec formal list`, and `spec audit`.",
                    "Query existing specifications (`spec context`, `spec wiki query`) and inspect governance policies for affected entities.",
                ],
                expected_outputs=["task_scope", "affected_specs"],
                transitions=[
                    WorkflowTransition(
                        to="specification", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "specification": WorkflowStage(
                title="Insert New Specifications",
                instructions=[
                    "Create or update structured specifications, contracts, invariants, and typed graph edges (`spec node create/update`, `spec edge add`).",
                    "Read the full text of the neighbors (`spec node neighbors`) and compare: the same subject with different behavior is a conflict, and a near copy is an update of the existing specification. Answer every neighbor with `spec node review`.",
                    "Register candidate code bindings (`spec bind`) for the planned public symbols, after the review.",
                    "Submit approval proposals for any protected (`approval_required`) specifications and await frontend consent.",
                ],
                context=["affected_specs", "applicable_instructions"],
                expected_outputs=["updated_specs", "neighbor_reviews", "planned_bindings"],
                transitions=[
                    WorkflowTransition(
                        to="formalization", when="agent_reported_done", gate="expected"
                    ),
                    WorkflowTransition(
                        to="formalization",
                        when="design_approved",
                        gate="human_approval",
                    ),
                ],
            ),
            "formalization": WorkflowStage(
                title="Insert Lean 4 Formalization",
                instructions=[
                    "Before writing a proof, run `spec formal neighbors <SPEC_ID>` and reuse the definitions that speak of the same thing, or record why the code is separate.",
                    "Create or update Lean 4 formal models and theorems (`formal_model` / `theorem` nodes linked via `formalizes` edges) for formalizable specifications.",
                    "Verify model assumptions and guarantee boundaries without conflating model proofs with implementation conformance.",
                    "If a specification is explicitly non-formalizable under project policy, document the justification before proceeding.",
                ],
                context=["affected_specs", "formal_artifacts"],
                expected_outputs=["lean_models", "lean_theorems"],
                transitions=[
                    WorkflowTransition(
                        to="spec_compile_red", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "spec_compile_red": WorkflowStage(
                title="Compile Specifications (Red Phase — Expected Failure)",
                instructions=[
                    "Run `spec inspect` (and `spec coverage`) BEFORE writing production code.",
                    "Confirm that IR structure and Lean formalization are valid while specification-to-code compilation FAILS as expected (`E205` missing bound symbols / `E501` uncovered symbols) because production code has not been written yet.",
                    BROWSER_RED_INSTRUCTION,
                ],
                checks=["structure", "bindings", "lean_static"],
                expected_outputs=["red_spec_compile_evidence"],
                transitions=[
                    WorkflowTransition(
                        to="test_authoring", when="expected_red_failure_observed", gate="expected"
                    ),
                    WorkflowTransition(
                        to="specification", when="spec_or_lean_invalid", gate="advisory"
                    ),
                ],
            ),
            "test_authoring": WorkflowStage(
                title="Write Tests (Red TDD Authoring)",
                instructions=[
                    "Write failing unit, integration, contract, and multi-step E2E tests covering all new specifications, edge cases, and error paths according to project conventions.",
                    "Do NOT implement production code yet; ensure assertions validate real specification behavior.",
                ],
                context=["affected_specs", "applicable_instructions"],
                expected_outputs=["new_tests"],
                transitions=[
                    WorkflowTransition(
                        to="test_run_red", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "test_run_red": WorkflowStage(
                title="Run Tests (Red Phase — Expected Failure)",
                instructions=[
                    "Execute the configured application test suite BEFORE writing production code.",
                    "Confirm that the newly authored tests FAIL for the expected reason (missing production implementation), proving the test suite genuinely guards the specification.",
                ],
                checks=["application_tests"],
                expected_outputs=["red_test_run_evidence"],
                transitions=[
                    WorkflowTransition(
                        to="implementation", when="expected_test_failure_observed", gate="expected"
                    ),
                    WorkflowTransition(
                        to="test_authoring", when="tests_did_not_fail_as_expected", gate="advisory"
                    ),
                ],
            ),
            "implementation": WorkflowStage(
                title="Write Production Code",
                instructions=[
                    "Implement production code according to project conventions adhering to Clean Code, SRP, Law of Demeter, and EU accessibility rules where applicable.",
                    "Bind every new public class/function (`spec bind`) so Spec-to-Code coverage reaches 100%.",
                ],
                context=["affected_specs", "applicable_instructions"],
                expected_outputs=["production_code", "resolved_bindings"],
                transitions=[
                    WorkflowTransition(
                        to="verification", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "verification": WorkflowStage(
                title="Run Tests & Specification Verification (Green Phase)",
                instructions=[
                    "Run BOTH the application test suite with the project coverage settings AND full specification verification (`spec run`, `spec coverage`, `spec audit`, project lint checks).",
                    _SHARED_CHECKS,
                    "Confirm the project test coverage threshold, 100% Spec-to-Code coverage, passing Lean/conformance checks, and updated `spec.lock`.",
                ],
                checks=["structure", "bindings", "lean_build", "application_tests"],
                expected_outputs=["passing_tests", "verified_spec_run"],
                transitions=[
                    WorkflowTransition(to="review", when="current_run_passed", gate="verified"),
                    WorkflowTransition(
                        to="implementation", when="check_failed", gate="advisory"
                    ),
                ],
            ),
            "review": WorkflowStage(
                title="Clean Code & Architectural Review",
                instructions=[
                    CLEAN_CODE_REVIEW_PROMPT,
                    "After any refactoring, recompile the LLM Wiki (`spec wiki compile` & `spec wiki lint`) and confirm final `spec run` passes on the current snapshot.",
                ],
                context=["affected_specs", "applicable_instructions"],
                expected_outputs=["clean_code_audit", "final_verified_run"],
                transitions=[
                    WorkflowTransition(
                        to="completed", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="implementation", when="refactoring_required", gate="advisory"
                    ),
                ],
            ),
            "completed": WorkflowStage(title="Completed"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )

    bugfix = WorkflowDefinition(
        id="bugfix",
        revision=3,
        title="Bugfix",
        description="Reproduce defect, add regression test, fix code, and verify.",
        initial_stage="guidance",
        terminal_stages=["completed", "cancelled"],
        stages={
            "guidance": WorkflowStage(
                title="Reproduce & Locate",
                instructions=[
                    "Query affected specs and reproduce the bug with a failing test.",
                ],
                transitions=[
                    WorkflowTransition(
                        to="implementation", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "implementation": WorkflowStage(
                title="Fix & Regression Test",
                instructions=[
                    "Fix the implementation without weakening protected specifications.",
                    _REVIEW_WHEN_CHANGED,
                ],
                transitions=[
                    WorkflowTransition(
                        to="verification", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "verification": WorkflowStage(
                title="Verification",
                instructions=["Run `spec run` to confirm all tests and checks pass.", _SHARED_CHECKS],
                checks=["structure", "bindings", "application_tests"],
                transitions=[
                    WorkflowTransition(
                        to="completed", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="implementation", when="check_failed", gate="advisory"
                    ),
                ],
            ),
            "completed": WorkflowStage(title="Completed"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )

    commit_and_push = WorkflowDefinition(
        id="commit_and_push",
        revision=1,
        title="Commit & Push (Full Pre-Push Verification Gate)",
        description=(
            "Best-practice Git commit and push workflow: secret/diff preflight, mandatory full "
            "test/coverage/lint/spec verification gate, atomic Conventional Commit, and human-gated remote push."
        ),
        initial_stage="preflight",
        terminal_stages=["completed", "cancelled"],
        stages={
            "preflight": WorkflowStage(
                title="Preflight Hygiene & Secret Scan",
                instructions=[
                    "Inspect `git status` and `git diff` to ensure only intended, cohesive changes are present (split unrelated edits into separate commits).",
                    "Verify zero leaked secrets, API keys, credentials, debug prints, or temporary files, and confirm all code, comments and messages follow project conventions.",
                ],
                expected_outputs=["clean_diff_scope", "secret_scan_clear"],
                transitions=[
                    WorkflowTransition(
                        to="full_verification", when="preflight_clean", gate="expected"
                    )
                ],
            ),
            "full_verification": WorkflowStage(
                title="Run All Tests, Coverage, Lint & Spec Checks",
                instructions=[
                    "Run the COMPLETE verification suite before committing, including applicable integration, UI and accessibility tests.",
                    "Run project lint checks, `spec coverage` (100% Spec-to-Code), `spec audit` (0 issues), `spec wiki compile`, `spec wiki lint` (0 issues), and `spec run`.",
                    "Do NOT commit or push until every single check passes on the exact current snapshot.",
                ],
                checks=["structure", "bindings", "lean_build", "application_tests"],
                expected_outputs=["all_tests_green", "verified_spec_run", "lint_clean"],
                transitions=[
                    WorkflowTransition(
                        to="stage_and_commit", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="preflight", when="check_failed", gate="advisory"
                    ),
                ],
            ),
            "stage_and_commit": WorkflowStage(
                title="Atomic Stage & Conventional Commit",
                instructions=[
                    "Stage only the verified files explicitly (`git add <paths>`) — never commit untracked secrets or build caches.",
                    "Commit using a clear Conventional Commit message (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`) explaining the intent and impact.",
                    "Confirm `git status` is clean after committing.",
                ],
                expected_outputs=["commit_sha"],
                transitions=[
                    WorkflowTransition(
                        to="push_approval", when="commit_created", gate="expected"
                    )
                ],
            ),
            "push_approval": WorkflowStage(
                title="Pre-Push Remote Gate",
                instructions=[
                    "Inspect the active branch (`git branch --show-current`) and outgoing commits (`git log @{u}..HEAD`).",
                    "Confirm no destructive force-push (`--force`) targets shared branches, and obtain explicit human approval before pushing to remote.",
                ],
                expected_outputs=["outgoing_commits_summary"],
                transitions=[
                    WorkflowTransition(
                        to="push", when="push_approved", gate="human_approval"
                    ),
                    WorkflowTransition(
                        to="completed", when="local_commit_only", gate="expected"
                    ),
                ],
            ),
            "push": WorkflowStage(
                title="Push to Remote & Verify Tracking",
                instructions=[
                    "Push committed changes to the remote branch (`git push`) without rewriting shared history.",
                    "Confirm remote push succeeded cleanly and local/remote refs match.",
                ],
                expected_outputs=["remote_push_confirmed"],
                transitions=[
                    WorkflowTransition(
                        to="completed", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "completed": WorkflowStage(title="Completed"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )

    refactor = WorkflowDefinition(
        id="refactor",
        revision=3,
        title="Safe Behavior-Preserving Refactoring",
        description=(
            "Baseline-verified refactoring workflow: lock in green baseline, add characterization "
            "tests, refactor incrementally for Clean Code/SRP/Law of Demeter, verify, and review."
        ),
        initial_stage="guidance",
        terminal_stages=["completed", "cancelled"],
        stages={
            "guidance": WorkflowStage(
                title="Identify Smells & Impact Analysis",
                instructions=[
                    "Run `spec guide`, `spec coverage`, and `spec impact` on target specifications and modules.",
                    "Identify SRP violations, Law of Demeter leaks, duplication, or inconsistent behavior to improve without changing external contracts.",
                ],
                expected_outputs=["refactoring_plan", "impact_report"],
                transitions=[
                    WorkflowTransition(
                        to="baseline_green", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "baseline_green": WorkflowStage(
                title="Verify Green Baseline Before Editing",
                instructions=[
                    "Run `spec run` BEFORE modifying any code to establish a verified green baseline.",
                ],
                checks=["structure", "bindings", "application_tests"],
                expected_outputs=["baseline_run_id"],
                transitions=[
                    WorkflowTransition(
                        to="characterization_tests",
                        when="current_run_passed",
                        gate="verified",
                    )
                ],
            ),
            "characterization_tests": WorkflowStage(
                title="Add Characterization & Boundary Tests",
                instructions=[
                    "Add any missing regression or characterization tests covering existing behavior before restructuring internals.",
                ],
                expected_outputs=["characterization_tests"],
                transitions=[
                    WorkflowTransition(
                        to="refactoring", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "refactoring": WorkflowStage(
                title="Apply Incremental Refactoring",
                instructions=[
                    "Apply small, behavior-preserving refactorings (assign each method to its owning class, enforce public interfaces only, separate assets cleanly).",
                    "Update AST bindings (`spec bind`) whenever symbols are renamed or moved so Spec-to-Code coverage stays at 100%.",
                    _REVIEW_WHEN_CHANGED,
                ],
                expected_outputs=["refactored_code", "updated_bindings"],
                transitions=[
                    WorkflowTransition(
                        to="verification", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "verification": WorkflowStage(
                title="Full Regression & Spec Verification",
                instructions=[
                    "Run full tests with the project coverage settings, project lint checks, `spec coverage`, `spec audit`, and `spec run`.",
                    _SHARED_CHECKS,
                ],
                checks=["structure", "bindings", "lean_build", "application_tests"],
                expected_outputs=["verified_spec_run"],
                transitions=[
                    WorkflowTransition(
                        to="review", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="refactoring", when="check_failed", gate="advisory"
                    ),
                ],
            ),
            "review": WorkflowStage(
                title="Clean Code & Encapsulation Review",
                instructions=[
                    CLEAN_CODE_REVIEW_PROMPT,
                    "Recompile LLM Wiki (`spec wiki compile` & `spec wiki lint`) if module boundaries changed, and confirm final `spec run` passes.",
                ],
                expected_outputs=["clean_code_audit"],
                transitions=[
                    WorkflowTransition(
                        to="completed", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="refactoring", when="refactoring_required", gate="advisory"
                    ),
                ],
            ),
            "completed": WorkflowStage(title="Completed"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )

    hotfix = WorkflowDefinition(
        id="hotfix",
        revision=1,
        title="Urgent Production Hotfix",
        description=(
            "Fast, minimal-blast-radius incident fix with mandatory failing regression test, "
            "full verification gate, and human release sign-off."
        ),
        initial_stage="triage",
        terminal_stages=["completed", "cancelled"],
        stages={
            "triage": WorkflowStage(
                title="Triage & Blast-Radius Impact",
                instructions=[
                    "Run `spec guide` and `spec impact` to locate the root cause and affected specifications.",
                    "Confirm protected specifications (`approval_required` / `immutable`) are not weakened.",
                ],
                expected_outputs=["root_cause", "affected_specs"],
                transitions=[
                    WorkflowTransition(
                        to="regression_test", when="root_cause_identified", gate="expected"
                    )
                ],
            ),
            "regression_test": WorkflowStage(
                title="Write Failing Regression Test",
                instructions=[
                    "Reproduce the incident with a deterministic failing regression test before patching production code.",
                ],
                expected_outputs=["failing_regression_test"],
                transitions=[
                    WorkflowTransition(
                        to="patch", when="reproduction_confirmed", gate="expected"
                    )
                ],
            ),
            "patch": WorkflowStage(
                title="Apply Minimal Targeted Fix",
                instructions=[
                    "Apply the smallest clean fix required to resolve the defect without unrelated refactors.",
                    "Refresh any affected AST bindings (`spec bind`).",
                ],
                expected_outputs=["minimal_patch"],
                transitions=[
                    WorkflowTransition(
                        to="verification", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "verification": WorkflowStage(
                title="Full Verification Gate",
                instructions=[
                    "Run all tests with the project coverage settings, project lint checks, `spec audit`, and `spec run`.",
                ],
                checks=["structure", "bindings", "lean_build", "application_tests"],
                expected_outputs=["verified_spec_run"],
                transitions=[
                    WorkflowTransition(
                        to="release_approval", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="patch", when="check_failed", gate="advisory"
                    ),
                ],
            ),
            "release_approval": WorkflowStage(
                title="Human Hotfix Sign-Off",
                instructions=[
                    "Present root cause, minimal diff, and passing `spec run` evidence for explicit human approval before deploying or pushing.",
                ],
                expected_outputs=["hotfix_approval"],
                transitions=[
                    WorkflowTransition(
                        to="completed", when="hotfix_approved", gate="human_approval"
                    ),
                    WorkflowTransition(
                        to="patch", when="changes_requested", gate="advisory"
                    ),
                ],
            ),
            "completed": WorkflowStage(title="Completed"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )

    release = WorkflowDefinition(
        id="release",
        revision=1,
        title="Versioned Release & Tagging",
        description=(
            "Semantic Versioning release pipeline: version bump, wiki/changelog sync, locked "
            "full verification gate, human release approval, and annotated Git tag."
        ),
        initial_stage="prepare",
        terminal_stages=["completed", "cancelled"],
        stages={
            "prepare": WorkflowStage(
                title="Version Bump & Release Notes",
                instructions=[
                    "Determine the next SemVer version (`MAJOR.MINOR.PATCH`) and update `pyproject.toml` and package `__version__`.",
                    "Review commits since the previous tag, update release notes, and run `spec wiki compile` + `spec wiki lint`.",
                ],
                expected_outputs=["target_version", "release_notes"],
                transitions=[
                    WorkflowTransition(
                        to="full_verification", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "full_verification": WorkflowStage(
                title="Release Candidate Full Verification",
                instructions=[
                    "Run the configured test suite and coverage checks, project lint checks, `spec coverage` (100%), `spec audit` (0 issues), `spec wiki lint` (0 issues), and `spec run`.",
                    "Confirm working tree cleanliness before requesting release approval.",
                ],
                checks=["structure", "bindings", "lean_build", "application_tests"],
                expected_outputs=["rc_verified_run"],
                transitions=[
                    WorkflowTransition(
                        to="release_gate", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="prepare", when="check_failed", gate="advisory"
                    ),
                ],
            ),
            "release_gate": WorkflowStage(
                title="Human Release Approval",
                instructions=[
                    "Request explicit human sign-off on the target version, changelog, and verified snapshot before tagging and publishing.",
                ],
                expected_outputs=["release_approval"],
                transitions=[
                    WorkflowTransition(
                        to="tag_and_publish", when="release_approved", gate="human_approval"
                    ),
                    WorkflowTransition(
                        to="prepare", when="changes_requested", gate="advisory"
                    ),
                ],
            ),
            "tag_and_publish": WorkflowStage(
                title="Annotated Git Tag & Build Verification",
                instructions=[
                    "Create an annotated Git tag (`git tag -a vX.Y.Z -m \"Release vX.Y.Z\"`), verify package build (`uv build`), and push commits and tags.",
                ],
                expected_outputs=["git_tag", "build_artifacts"],
                transitions=[
                    WorkflowTransition(
                        to="completed", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "completed": WorkflowStage(title="Completed"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )

    security_audit = WorkflowDefinition(
        id="security_audit",
        revision=1,
        title="Security, Accessibility & Dependency Audit",
        description=(
            "Periodic hardening workflow checking OWASP/XSS/path-traversal defenses, read-only "
            "boundaries, EU EN 301 549 / WCAG 2.1 AA contrast, and dependency hygiene."
        ),
        initial_stage="scope_and_scan",
        terminal_stages=["completed", "cancelled"],
        stages={
            "scope_and_scan": WorkflowStage(
                title="Threat Surface & Compliance Scan",
                instructions=[
                    "Audit path-traversal guards, HTML/Markdown XSS sanitization, `--read-only` mutation blocks, secret hygiene, and dependency versions.",
                    "Run applicable accessibility checks for supported interfaces and themes.",
                ],
                expected_outputs=["audit_findings"],
                transitions=[
                    WorkflowTransition(
                        to="remediation", when="findings_identified", gate="expected"
                    ),
                    WorkflowTransition(
                        to="verification", when="no_findings", gate="expected"
                    ),
                ],
            ),
            "remediation": WorkflowStage(
                title="Remediate Findings & Add Security Tests",
                instructions=[
                    "Fix all discovered security or accessibility issues and add permanent regression tests guarding each finding.",
                ],
                expected_outputs=["security_fixes", "regression_tests"],
                transitions=[
                    WorkflowTransition(
                        to="verification", when="agent_reported_done", gate="expected"
                    )
                ],
            ),
            "verification": WorkflowStage(
                title="Full Verification & Compliance Gate",
                instructions=[
                    "Run the complete project test suite and coverage checks, project lint checks, `spec coverage`, `spec audit`, and `spec run`.",
                ],
                checks=["structure", "bindings", "lean_build", "application_tests"],
                expected_outputs=["verified_audit_run"],
                transitions=[
                    WorkflowTransition(
                        to="completed", when="current_run_passed", gate="verified"
                    ),
                    WorkflowTransition(
                        to="remediation", when="check_failed", gate="advisory"
                    ),
                ],
            ),
            "completed": WorkflowStage(title="Completed"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )

    return [feature, bugfix, commit_and_push, refactor, hotfix, release, security_audit]


class WorkflowService:
    """Manages workflow definitions, persistent tasks, transitions, and human gates."""

    def __init__(self, repo: SpecRepository, approvals: ApprovalService) -> None:
        self.repo = repo
        self.approvals = approvals

    def list_workflows(self) -> list[WorkflowDefinition]:
        return self.repo.list_workflows()

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition | None:
        return self.repo.get_workflow(workflow_id)

    def save_workflow(self, workflow: WorkflowDefinition) -> WorkflowDefinition:
        self.repo.save_workflow(workflow)
        self.repo.rebuild_index()
        return workflow

    def list_tasks(self) -> list[TaskRecord]:
        return self.repo.list_tasks()

    def task_feed(
        self, *, offset: int, limit: int, anchor: str | None, loaded_ids: list[str] | None = None
    ) -> dict:
        tasks = sorted(self.list_tasks(), key=lambda task: (task.updated_at, task.id), reverse=True)
        if loaded_ids is not None:
            return self._retained_task_page(tasks, loaded_ids, limit)
        if anchor:
            offset = next((i for i, task in enumerate(tasks) if task.id == anchor), offset)
        offset = min(max(offset, 0), max(0, len(tasks) - 1))
        return {"items": tasks[offset:offset + limit], "offset": offset, "total": len(tasks)}

    @staticmethod
    def _retained_task_page(tasks: list[TaskRecord], loaded_ids: list[str], limit: int) -> dict:
        """Return current copies of retained tasks and the next previously unseen records."""
        by_id = {task.id: task for task in tasks}
        retained = [by_id[task_id] for task_id in dict.fromkeys(loaded_ids) if task_id in by_id]
        loaded = set(loaded_ids)
        unseen = [task for task in tasks if task.id not in loaded]
        return {"retained": retained, "items": unseen[:limit], "head": tasks[:limit], "total": len(tasks)}

    def get_task(self, task_id: str) -> TaskRecord | None:
        return self.repo.get_task(task_id)

    def execute_approved_transition(
        self,
        task_id: str,
        *,
        to_stage: str,
        approval_id: str,
        reason: str = "",
    ) -> dict[str, Any]:
        """Apply a human-approved workflow stage transition."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found.")
        wf = self.repo.get_workflow(task.workflow_id)
        from_stage = task.stage
        task.stage = to_stage
        if to_stage not in task.visited_stages:
            task.visited_stages.append(to_stage)
        task.checkpoint += 1
        task.updated_at = utc_now()
        if wf and to_stage in wf.terminal_stages:
            task.state = "completed" if to_stage == "completed" else "cancelled"
        else:
            task.state = "active"
        task.history.append(
            TaskTransitionEvent(
                from_stage=from_stage,
                to_stage=to_stage,
                outcome="human_approved",
                reason=reason,
                gate_type="human_approval",
                approval_id=approval_id,
            )
        )
        self.repo.save_task(task)
        self.repo.rebuild_index()
        return {
            "operation": "workflow.transition",
            "task_id": task.id,
            "from_stage": from_stage,
            "to_stage": to_stage,
            "state": task.state,
        }

    def handle_rejected_transition(
        self,
        task_id: str,
        *,
        approval_id: str,
        decision: str,
        reason: str = "",
    ) -> None:
        """Unblock a task back to `active` in its current stage when a human gate is declined."""
        task = self.repo.get_task(task_id)
        if task is None or task.state != "blocked_on_approval":
            return
        task.state = "active"
        task.checkpoint += 1
        task.updated_at = utc_now()
        task.history.append(
            TaskTransitionEvent(
                from_stage=task.stage,
                to_stage=task.stage,
                outcome=decision,
                reason=reason,
                gate_type="human_approval",
                approval_id=approval_id,
            )
        )
        self.repo.save_task(task)
        self.repo.rebuild_index()

    def start_task(
        self,
        workflow_id: str,
        goal: str,
        *,
        affected_specs: list[str] | None = None,
        proposed: bool = False,
    ) -> TaskRecord:
        wf = self.repo.get_workflow(workflow_id)
        if wf is None:
            raise ValueError(f"Workflow '{workflow_id}' not found.")
        with self.repo.exclusive():
            task = TaskRecord(
                id=self.repo.next_task_id(),
                goal=goal,
                workflow_id=wf.id,
                workflow_revision=wf.revision,
                stage=wf.initial_stage,
                state="proposed" if proposed else "active",
                visited_stages=[wf.initial_stage],
                affected_specs=affected_specs or [],
                checkpoint=1,
            )
            self.repo.save_task(task)
        self.repo.rebuild_index()
        return task

    @staticmethod
    def can_defer(task: TaskRecord) -> bool:
        """Only untouched work may return to discussion, never a gate in progress."""
        return (
            task.state == "active"
            and not (task.pending or task.pending_requirement or task.last_run)
            and task.visited_stages == [task.stage]
            and all(event.outcome in {"activated", "deferred"} for event in task.history)
        )

    def set_proposed(self, task_id: str, *, proposed: bool) -> TaskRecord:
        """Change scheduling only, preserving the workflow stage and all gates."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise ValueError(f"Task '{task_id}' not found.")
        if proposed and not self.can_defer(task):
            raise ValueError("Only untouched active tasks can be deferred.")
        if not proposed and task.state != "proposed":
            raise ValueError("Only proposed tasks can be activated.")
        task.state = "proposed" if proposed else "active"
        task.history.append(TaskTransitionEvent(
            from_stage=task.stage, to_stage=task.stage,
            outcome="deferred" if proposed else "activated",
        ))
        task.checkpoint += 1
        task.updated_at = utc_now()
        self.repo.save_task(task)
        self.repo.rebuild_index()
        return task

    def get_current(self, task_id: str) -> dict[str, Any]:
        """Idempotent inspection of current stage instructions and valid transitions."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise ValueError(f"Task '{task_id}' not found.")
        wf = self.repo.get_workflow(task.workflow_id)
        if wf is None:
            raise ValueError(f"Workflow '{task.workflow_id}' not found.")
        stage_def = wf.stages.get(task.stage, WorkflowStage(title=task.stage))
        instructions = list(stage_def.instructions)
        if wf.id == "feature" and task.stage == "spec_compile_red" and BROWSER_RED_INSTRUCTION not in instructions:
            instructions.append(BROWSER_RED_INSTRUCTION)
        return {
            "task": task.id,
            "goal": task.goal,
            "workflow": wf.id,
            "workflow_revision": task.workflow_revision,
            "stage": task.stage,
            "stage_title": stage_def.title or task.stage,
            "state": task.state,
            "checkpoint": task.checkpoint,
            "instructions": instructions,
            "expected_outputs": stage_def.expected_outputs,
            "checks": stage_def.checks,
            "affected_specs": task.affected_specs,
            "pending_requirement": task.pending_requirement,
            "possible_transitions": [] if task.pending_requirement or task.state == "proposed" else [
                t.model_dump(mode="json") for t in stage_def.transitions
            ],
        }

    def requirement_change(
        self, task_id: str, *, reason: str = "", spec: str = "", requirement: str = "",
        scenario: str = "", test: str = "",
    ) -> dict[str, Any]:
        """Pause for a changed requirement, then attach approved SDD evidence in place."""
        task = self.repo.get_task(task_id)
        if not task or task.state != "active" or task.stage not in {"implementation", "verification"}:
            raise ValueError("An active implementation or verification task is required.")
        evidence = None
        if reason.strip():
            if task.pending_requirement or any((spec, requirement, scenario, test)):
                raise ValueError("Finish the pending change first. Supply a reason separately.")
            task.pending_requirement = reason.strip()
            message = task.pending_requirement
        else:
            if not task.pending_requirement:
                raise ValueError("Open a requirement change with --reason first.")
            node = self.repo.get_node(spec)
            if not node or node.kind not in SPEC_STRICT_KINDS or node.status != NodeStatus.active:
                raise ValueError("Provide an active specification with --spec.")
            req = next((r for r in node.payload.get("requirements", []) if r["id"] == requirement), None)
            case = next((c for c in node.payload.get("scenarios", []) if c["name"] == scenario), None)
            if not req or not case:
                raise ValueError("Match --requirement and --scenario to the applied specification.")
            path, _, name = test.partition("::")
            file = self.repo.resolve_project_path(path)
            if not file or file.suffix != ".py" or not file.is_file() or not name.startswith("test_"):
                raise ValueError("Use --test path/to/test_file.py::test_function.")
            try:
                tree = ast.parse(file.read_bytes())
            except (OSError, SyntaxError) as exc:
                raise ValueError("Cannot parse the regression test.") from exc
            if not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name
                       for n in tree.body):
                raise ValueError("Regression test function not found.")
            evidence = dict(spec=spec, revision=node.revision, requirement=req, scenario=case, test=test)
            message = f"{task.pending_requirement} | {spec}@{node.revision} {requirement} | {scenario} | {test}"
            if spec not in task.affected_specs:
                task.affected_specs.append(spec)
            task.pending_requirement = ""
        task.checkpoint += 1
        task.updated_at = utc_now()
        task.history.append(TaskTransitionEvent(
            from_stage=task.stage, to_stage=task.stage, reason=message, gate_type="requirement",
            outcome="recorded" if evidence else "pending", requirement_change=evidence,
        ))
        self.repo.save_task(task)
        self.repo.rebuild_index()
        return self.get_current(task.id)

    def transition(
        self,
        task_id: str,
        *,
        to_stage: str | None = None,
        outcome: str = "done",
        reason: str = "",
        require_human_gate: bool = False,
        browser_red_evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Advance a task to the next stage, enforcing verified or human_approval gates."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise ValueError(f"Task '{task_id}' not found.")
        if task.state == "proposed":
            raise ValueError("Activate the proposed task before changing stages.")
        if task.pending_requirement:
            raise ValueError("Complete the pending requirement with workflow change before advancing.")
        if task.state == "blocked_on_approval":
            raise ValueError(
                f"Task '{task_id}' is blocked awaiting human approval; resolve the pending approval first."
            )
        wf = self.repo.get_workflow(task.workflow_id)
        if wf is None:
            raise ValueError(f"Workflow '{task.workflow_id}' not found.")

        stage_def = wf.stages.get(task.stage)
        if stage_def is None or not stage_def.transitions:
            raise ValueError(f"No transitions available from stage '{task.stage}'.")

        chosen: WorkflowTransition | None = None
        if to_stage:
            for tr in stage_def.transitions:
                if tr.to == to_stage and (not require_human_gate or tr.gate == "human_approval"):
                    chosen = tr
                    break
            if chosen is None:
                for tr in stage_def.transitions:
                    if tr.to == to_stage:
                        chosen = tr
                        break
        else:
            chosen = stage_def.transitions[0]

        if chosen is None:
            raise ValueError(f"Invalid target stage '{to_stage}' from '{task.stage}'.")

        browser_red = None
        if browser_red_evidence is not None:
            if (wf.id != "feature" or task.stage != "spec_compile_red" or chosen.to != "test_authoring"
                    or chosen.gate != "expected" or require_human_gate):
                raise ValueError("Browser red evidence is only valid for a feature compile-red transition to test authoring.")
            browser_red = BrowserRedEvidence.model_validate(browser_red_evidence)
            if browser_red.exit_code == 0:
                raise ValueError("Browser red evidence requires a failed scenario with nonzero exit code.")

        # Verified gate: require latest run to pass on current snapshot
        if chosen.gate == "verified" or chosen.when == "current_run_passed":
            runs = self.repo.list_runs()
            current_snap = self.repo.compute_snapshot()
            if (not runs or not runs[0].ok or runs[0].snapshot != current_snap
                    or runs[0].verification_digest != self.repo.verification_digest()):
                raise ValueError(
                    "Verified gate unsatisfied: latest `spec run` must pass on the current snapshot."
                )
            task.last_run = runs[0].id

        # Human approval gate -> create pending ApprovalRequest for the frontend
        if chosen.gate == "human_approval" or require_human_gate:
            approval = self.approvals.create_request(
                category=ApprovalCategory.workflow_human_gate,
                title=f"Workflow gate: {task.id} ({task.stage} -> {chosen.to})",
                rationale=reason or f"Task '{task.goal}' requests transition from '{task.stage}' to '{chosen.to}'.",
                action=ApprovalAction(
                    operation="workflow.transition",
                    target_ids=[task.id],
                    expected_revisions={task.id: task.checkpoint},
                    payload={"to_stage": chosen.to, "reason": reason, "outcome": outcome},
                ),
                diff=ApprovalDiff(
                    format="structured_fields",
                    entries=[
                        ApprovalDiffEntry(
                            entity_id=task.id,
                            entity_kind="task",
                            entity_title=task.goal,
                            before={"stage": task.stage, "state": task.state},
                            after={"stage": chosen.to, "state": "active"},
                        )
                    ],
                ),
                source=ApprovalSource(
                    actor="agent",
                    task_id=task.id,
                    workflow_stage=task.stage,
                    command="workflow.next",
                ),
                trigger=ApprovalTrigger(
                    policy="human_approval",
                    policy_source=f"workflow:{wf.id}:{task.stage}",
                    reason=f"Stage transition gate ({chosen.when})",
                ),
            )
            task.state = "blocked_on_approval"
            task.updated_at = utc_now()
            self.repo.save_task(task)
            return {
                "status": "pending_approval",
                "approval_id": approval.id,
                "task": task.id,
                "from_stage": task.stage,
                "to_stage": chosen.to,
            }

        from_stage = task.stage
        task.stage = chosen.to
        if chosen.to not in task.visited_stages:
            task.visited_stages.append(chosen.to)
        task.checkpoint += 1
        task.updated_at = utc_now()
        if chosen.to in wf.terminal_stages:
            task.state = "completed" if chosen.to == "completed" else "cancelled"
        else:
            task.state = "active"
        task.history.append(
            TaskTransitionEvent(
                from_stage=from_stage,
                to_stage=chosen.to,
                outcome=outcome,
                reason=reason,
                gate_type=chosen.gate,
                run_id=task.last_run,
                browser_red_evidence=browser_red,
            )
        )
        self.repo.save_task(task)
        self.repo.rebuild_index()
        return {
            "status": "transitioned",
            "task": task.id,
            "from_stage": from_stage,
            "to_stage": chosen.to,
            "state": task.state,
            "checkpoint": task.checkpoint,
        }

    def go_back(self, task_id: str, *, to_stage: str, reason: str = "") -> dict[str, Any]:
        """Record an explicit backward transition to a prior stage without erasing history."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise ValueError(f"Task '{task_id}' not found.")
        if task.state == "proposed":
            raise ValueError("Activate the proposed task before changing stages.")
        if task.pending_requirement or task.state == "blocked_on_approval":
            raise ValueError("Resolve the pending requirement or approval before rollback.")
        wf = self.repo.get_workflow(task.workflow_id)
        if wf is None or to_stage not in wf.stages:
            raise ValueError(f"Target stage '{to_stage}' does not exist in workflow '{task.workflow_id}'.")
        visited = task.visited_stages
        if to_stage not in visited or (
            task.stage in visited and visited.index(to_stage) > visited.index(task.stage)
        ):
            raise ValueError(f"Stage '{to_stage}' does not come before '{task.stage}' in this task.")
        from_stage = task.stage
        task.stage = to_stage
        task.state = "active"
        task.checkpoint += 1
        task.updated_at = utc_now()
        task.history.append(
            TaskTransitionEvent(
                from_stage=from_stage,
                to_stage=to_stage,
                outcome="back",
                reason=reason or "Explicit rollback to prior stage",
                gate_type="advisory",
            )
        )
        self.repo.save_task(task)
        self.repo.rebuild_index()
        return {
            "status": "rolled_back",
            "task": task.id,
            "from_stage": from_stage,
            "to_stage": to_stage,
            "checkpoint": task.checkpoint,
        }

    def cancel_task(self, task_id: str, *, reason: str = "") -> dict[str, Any]:
        """Cancel an active or blocked task cleanly while preserving audit history."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise ValueError(f"Task '{task_id}' not found.")
        from_stage = task.stage
        task.stage = "cancelled"
        task.state = "cancelled"
        task.checkpoint += 1
        task.updated_at = utc_now()
        task.history.append(
            TaskTransitionEvent(
                from_stage=from_stage,
                to_stage="cancelled",
                outcome="cancelled",
                reason=reason or "Cancelled by request",
                gate_type="advisory",
            )
        )
        self.repo.save_task(task)
        self.repo.rebuild_index()
        return {"status": "cancelled", "task": task.id, "checkpoint": task.checkpoint}

    def render_mermaid(self, workflow: WorkflowDefinition, *, active_stage: str | None = None) -> str:
        """Render a Mermaid state diagram for a workflow definition."""
        lines = ["flowchart TD"]
        for stage_id, stage in workflow.stages.items():
            label = (stage.title or stage_id).replace('"', "'")
            lines.append(f'    {stage_id}["{label}"]')
        for stage_id, stage in workflow.stages.items():
            for tr in stage.transitions:
                edge_lbl = tr.when.replace('"', "'")
                if tr.gate == "human_approval":
                    edge_lbl += " [human approval]"
                elif tr.gate == "verified":
                    edge_lbl += " [verified]"
                lines.append(f'    {stage_id} -->|"{edge_lbl}"| {tr.to}')
        if active_stage and active_stage in workflow.stages:
            lines.append(f"    style {active_stage} fill:#4f46e5,color:#ffffff,stroke:#312e81,stroke-width:2px")
        return "\n".join(lines)
