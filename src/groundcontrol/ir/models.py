"""Typed Pydantic v2 models for the GroundControl Specification IR."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from groundcontrol.config.project import defaults as project_defaults
from groundcontrol.config.project import embedding as embedding_defaults
from groundcontrol.config.ui import preferences as ui_defaults


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class NodeKind(StrEnum):
    project = "project"
    domain = "domain"
    module = "module"
    component = "component"
    concept = "concept"
    requirement = "requirement"
    spec = "spec"
    contract = "contract"
    invariant = "invariant"
    constraint = "constraint"
    decision = "decision"
    formal_model = "formal_model"
    theorem = "theorem"
    test = "test"


class NodeStatus(StrEnum):
    draft = "draft"
    active = "active"
    deprecated = "deprecated"
    superseded = "superseded"
    archived = "archived"


class PolicyMode(StrEnum):
    mutable = "mutable"
    approval_required = "approval_required"
    inherit = "inherit"
    immutable = "immutable"


class EdgeType(StrEnum):
    parent_of = "parent_of"
    depends_on = "depends_on"
    implements = "implements"
    formalizes = "formalizes"
    constrains = "constrains"
    verifies = "verifies"
    refines = "refines"
    supersedes = "supersedes"
    contradicts = "contradicts"
    applies_to = "applies_to"
    affects = "affects"


class CheckStatus(StrEnum):
    passed = "passed"
    failed = "failed"
    not_required = "not_required"
    not_configured = "not_configured"
    blocked = "blocked"
    stale = "stale"
    error = "error"
    cancelled = "cancelled"


class BindingStatus(StrEnum):
    resolved = "resolved"
    missing = "missing"
    ambiguous = "ambiguous"
    error = "error"


class InstructionPriority(StrEnum):
    required = "required"
    preference = "preference"
    suggestion = "suggestion"


class ApprovalCategory(StrEnum):
    spec_modification = "spec_modification"
    formal_modification = "formal_modification"
    process_modification = "process_modification"
    workflow_human_gate = "workflow_human_gate"
    high_impact_action = "high_impact_action"
    agent_decision_request = "agent_decision_request"


class ApprovalStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    changes_requested = "changes_requested"
    cancelled = "cancelled"
    stale = "stale"
    expired = "expired"


class PolicyConfig(BaseModel):
    mode: PolicyMode = PolicyMode.inherit
    reason: str = ""


class EffectivePolicy(BaseModel):
    declared: PolicyMode
    effective: PolicyMode
    source: str
    reason: str = ""


class NodeHistoryEntry(BaseModel):
    revision: int
    timestamp: str = Field(default_factory=utc_now)
    title: str
    status: NodeStatus
    policy: PolicyConfig
    payload: dict[str, Any] = Field(default_factory=dict)
    approval_id: str | None = None
    note: str = ""


class SpecNode(BaseModel):
    id: str
    kind: NodeKind
    schema_version: int = 1
    revision: int = 1
    status: NodeStatus = NodeStatus.active
    scope: str = ""
    title: str
    payload: dict[str, Any] = Field(default_factory=dict)
    policy: PolicyConfig = Field(default_factory=PolicyConfig)
    provenance: str = "agent"
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)
    history: list[NodeHistoryEntry] = Field(default_factory=list)


class SpecEdge(BaseModel):
    id: str
    source: str
    target: str
    type: EdgeType
    origin: str = "declared"
    reason: str = ""
    revision: int = 1
    created_at: str = Field(default_factory=utc_now)


class BindingRecord(BaseModel):
    id: str
    spec_id: str
    language: str = "python"
    path: str
    qualified_name: str
    kind: str = "function"
    coverage: str = "direct"
    dependency_mode: str = "conservative"
    status: BindingStatus = BindingStatus.resolved
    source_hash: str = ""
    ast_hash: str = ""
    signature_hash: str = ""
    line_start: int | None = None
    line_end: int | None = None
    candidates: list[str] = Field(default_factory=list)
    updated_at: str = Field(default_factory=utc_now)


class InstructionRecord(BaseModel):
    id: str
    category: str = "best_practice"
    scope: dict[str, Any] = Field(default_factory=dict)
    stages: list[str] = Field(default_factory=list)
    priority: InstructionPriority = InstructionPriority.required
    instruction: str
    reason: str = ""
    policy: PolicyMode = PolicyMode.mutable
    status: NodeStatus = NodeStatus.active
    revision: int = 1
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)


class WorkflowTransition(BaseModel):
    to: str
    when: str = "agent_reported_done"
    gate: str = "advisory"  # advisory | expected | verified | human_approval


class WorkflowStage(BaseModel):
    title: str = ""
    instructions: list[str] = Field(default_factory=list)
    context: list[str] = Field(default_factory=list)
    expected_outputs: list[str] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    transitions: list[WorkflowTransition] = Field(default_factory=list)


class WorkflowDefinition(BaseModel):
    id: str
    revision: int = 1
    title: str = ""
    description: str = ""
    initial_stage: str = "guidance"
    terminal_stages: list[str] = Field(default_factory=lambda: ["completed", "cancelled"])
    stages: dict[str, WorkflowStage] = Field(default_factory=dict)
    policy: PolicyMode = PolicyMode.mutable


class BrowserRedEvidence(BaseModel):
    """A failed browser scenario submitted for a frontend-only compile-red phase."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    frontend_only: Literal[True]
    scenario: str = Field(min_length=1)
    command: str = Field(min_length=1)
    exit_code: int
    failure: str = Field(min_length=1)


class TaskTransitionEvent(BaseModel):
    browser_red_evidence: BrowserRedEvidence | None = None
    requirement_change: dict[str, Any] | None = None
    timestamp: str = Field(default_factory=utc_now)
    from_stage: str
    to_stage: str
    outcome: str = ""
    reason: str = ""
    gate_type: str = "advisory"
    run_id: str | None = None
    approval_id: str | None = None


class TaskRecord(BaseModel):
    pending_requirement: str = ""
    id: str
    goal: str
    workflow_id: str
    workflow_revision: int = 1
    stage: str
    state: str = "active"  # proposed | active | completed | cancelled | blocked_on_approval
    visited_stages: list[str] = Field(default_factory=list)
    affected_specs: list[str] = Field(default_factory=list)
    pending: list[str] = Field(default_factory=list)
    last_run: str | None = None
    checkpoint: int = 1
    history: list[TaskTransitionEvent] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)


class ApprovalSource(BaseModel):
    actor: str = "agent"
    task_id: str | None = None
    workflow_stage: str | None = None
    todo_id: str | None = None
    command: str = ""


class ApprovalTrigger(BaseModel):
    policy: str = "approval_required"
    policy_source: str = ""
    reason: str = ""


class ApprovalAction(BaseModel):
    operation: str
    target_ids: list[str] = Field(default_factory=list)
    expected_revisions: dict[str, int] = Field(default_factory=dict)
    payload: dict[str, Any] = Field(default_factory=dict)


class ApprovalDiffEntry(BaseModel):
    entity_id: str
    entity_kind: str
    entity_title: str = ""
    before: dict[str, Any] = Field(default_factory=dict)
    after: dict[str, Any] = Field(default_factory=dict)


class ApprovalDiff(BaseModel):
    format: str = "structured_fields"
    entries: list[ApprovalDiffEntry] = Field(default_factory=list)
    options: list[dict[str, Any]] = Field(default_factory=list)


class ApprovalImpact(BaseModel):
    direct: list[str] = Field(default_factory=list)
    transitive: list[str] = Field(default_factory=list)
    protected: list[str] = Field(default_factory=list)
    invalidated_evidence: list[str] = Field(default_factory=list)
    policy_relaxed: bool = False


class ApprovalResolution(BaseModel):
    decision: ApprovalStatus
    decided_by: str = "user"
    decided_at: str = Field(default_factory=utc_now)
    note: str = ""
    selected_option: str | None = None
    selected_ids: list[str] = Field(default_factory=list)
    execution_result: dict[str, Any] | None = None


class ApprovalRequest(BaseModel):
    id: str
    schema_version: int = 1
    category: ApprovalCategory
    status: ApprovalStatus = ApprovalStatus.pending
    title: str
    created_at: str = Field(default_factory=utc_now)
    expires_at: str | None = None
    revises: str | None = None
    source: ApprovalSource = Field(default_factory=ApprovalSource)
    trigger: ApprovalTrigger = Field(default_factory=ApprovalTrigger)
    rationale: str = ""
    action: ApprovalAction
    diff: ApprovalDiff = Field(default_factory=ApprovalDiff)
    impact: ApprovalImpact = Field(default_factory=ApprovalImpact)
    resolution: ApprovalResolution | None = None


class NotificationEvent(BaseModel):
    id: str
    created_at: str = Field(default_factory=utc_now)
    kind: str = "approval_requested"  # approval_requested | approval_resolved | run_finished | audit_due | info
    severity: str = "info"  # info | warning | error | action_required
    title: str
    message: str = ""
    approval_id: str | None = None
    entity_id: str | None = None
    run_id: str | None = None
    read: bool = False


class Diagnostic(BaseModel):
    code: str
    severity: str = "error"  # error | warning | info
    reason: str
    message: str
    entity_refs: list[str] = Field(default_factory=list)
    location: str | None = None
    expected: Any = None
    actual: Any = None
    input_data: Any = None
    suggested_action: str = ""


class RunRecord(BaseModel):
    verification_digest: str = ""
    id: str
    schema_version: int = 1
    timestamp: str = Field(default_factory=utc_now)
    duration_seconds: float = 0.0
    snapshot: str
    snapshot_after: str = ""
    ok: bool = False
    checks: dict[str, CheckStatus] = Field(default_factory=dict)
    diagnostics: list[Diagnostic] = Field(default_factory=list)
    test_summary: dict[str, int] = Field(default_factory=dict)
    test_command: list[str] = Field(default_factory=list)
    test_output: str = ""
    invalidated: list[str] = Field(default_factory=list)
    lock_updated: bool = False
    completed_todos: list[str] = Field(default_factory=list)


class LockEntry(BaseModel):
    spec_id: str
    spec_hash: str
    symbol_hash: str = ""
    ast_hash: str = ""
    signature_hash: str = ""
    dependency_hash: str = ""
    model_hash: str = ""
    test_hash: str = ""


class Lockfile(BaseModel):
    verification_digest: str = ""
    schema_version: int = 1
    fingerprint_algorithm: str = "sha256-v1"
    verified_run: str | None = None
    verified_snapshot: str = ""
    updated_at: str = Field(default_factory=utc_now)
    entries: dict[str, LockEntry] = Field(default_factory=dict)
    spec_hashes: dict[str, str] = Field(default_factory=dict)
    lean_hashes: dict[str, str] = Field(default_factory=dict)
    lean_toolchain: str = ""


class TestingConfig(BaseModel):
    command: list[str] = Field(default_factory=lambda: list(project_defaults.TEST_COMMAND))
    cwd: str = "."
    timeout_seconds: int = project_defaults.TEST_TIMEOUT
    runner: str = project_defaults.TEST_RUNNER
    require_nonempty_suite: bool = False


class EmbeddingConfig(BaseModel):
    provider: str = embedding_defaults.PROVIDER
    model: str = embedding_defaults.MODEL
    output_dimensionality: int = embedding_defaults.DIMENSIONS
    enabled: bool = True
    index_markdown_docs: bool = True
    chunk_size: int = embedding_defaults.CHUNK_SIZE
    chunk_overlap: int = embedding_defaults.CHUNK_OVERLAP


class ExclusionKind(StrEnum):
    path_glob = "path_glob"
    symbol_pattern = "symbol_pattern"
    code_region = "code_region"


class ExclusionScope(StrEnum):
    coverage = "coverage"
    search = "search"
    all = "all"


class ExclusionRule(BaseModel):
    """Authoritative rule excluding files, symbols, or line regions from coverage/search (S026)."""

    id: str
    kind: ExclusionKind
    pattern: str
    applies_to: ExclusionScope = ExclusionScope.coverage
    reason: str
    enabled: bool = True
    created_by: str = "human"
    created_at: str = Field(default_factory=utc_now)


class NeighborVerdict(StrEnum):
    """What an author says about one specification that is close to theirs (S075)."""

    distinct = "distinct"
    refines = "refines"
    depends = "depends"
    duplicate = "duplicate"
    conflict = "conflict"


class NeighborAnswer(BaseModel):
    """One neighbor, with its text at the time of the review. No verdict means no answer yet."""

    neighbor_id: str
    neighbor_hash: str = ""
    verdict: NeighborVerdict | None = None
    note: str = ""
    earlier_verdict: NeighborVerdict | None = None  # About a text that has changed since then (S078).
    earlier_note: str = ""


class HeldChange(BaseModel):
    """A new text of an active specification that waits for its review."""

    patch: dict[str, Any]
    expected_revision: int
    rationale: str = ""
    task_id: str | None = None
    batch: bool = False  # Applied by running the batch again, so that all of it changes at once.


class NeighborReview(BaseModel):
    """The answers about every neighbor of one text of a specification. Its ID is the specification's."""

    schema_version: int = 1
    id: str
    spec_hash: str
    answers: list[NeighborAnswer] = Field(default_factory=list)
    text: dict[str, Any] | None = None  # What `spec_hash` stands for, until it is the saved text.
    earlier_text: dict[str, Any] | None = None  # What the earlier verdicts were about.
    draft: bool = False
    held: HeldChange | None = None
    approval_id: str | None = None
    conflict_accepted: bool = False
    changing_ids: list[str] = Field(default_factory=list)
    instruction: str = ""
    updated_at: str = Field(default_factory=utc_now)

    @property
    def is_answered(self) -> bool:
        """Every neighbor has a verdict, so the verdicts were acted on or are about to be."""
        return all(answer.verdict for answer in self.answers)

    @property
    def is_waiting(self) -> bool:
        """A new specification or a new text is held until somebody decides."""
        return self.draft or self.held is not None


class ProjectConfig(BaseModel):
    complexity_limit: int = Field(default=project_defaults.COMPLEXITY_LIMIT, ge=1)
    schema_version: int = 1
    project_name: str = project_defaults.PROJECT_NAME
    description: str = ""
    default_policy: PolicyMode = PolicyMode.mutable
    docs_dir: str = project_defaults.DOCS_DIR
    formal_dir: str = project_defaults.FORMAL_DIR
    manage_agents_md: bool = True
    require_lean: bool = False
    require_sdd_schema: bool = False
    require_todo_traceability: bool = False
    require_neighbor_review: bool = False
    require_behavior_coverage: bool = False
    required_coverage_paths: list[str] = Field(default_factory=list)
    required_coverage_extensions: list[str] = Field(default_factory=lambda: [project_defaults.COVERAGE_EXTENSION])
    exclusions: list[ExclusionRule] = Field(default_factory=list)
    approval_modes: dict[str, str] = Field(default_factory=lambda: dict(project_defaults.APPROVAL_MODES))
    testing: TestingConfig = Field(default_factory=TestingConfig)
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)


class UiPreferences(BaseModel):
    """Persistent local dashboard viewing preferences stored outside repository snapshots."""

    schema_version: int = 1
    dark_mode: bool = ui_defaults.DARK_MODE
    diff_mode: Literal["side_by_side", "unified", "raw"] = ui_defaults.DIFF_MODE
    diff_show_unchanged: bool = ui_defaults.DIFF_SHOW_UNCHANGED
    search_mode: Literal["hybrid", "semantic", "lexical"] = ui_defaults.SEARCH_MODE
    report_view: str = ui_defaults.REPORT_VIEW
    report_format: Literal["markdown", "html", "mermaid", "dot"] = ui_defaults.REPORT_FORMAT
    # Event types that the user unchecked. Unknown names are harmless, and new types are shown.
    activity_hidden_types: list[str] = Field(default_factory=list)
    todo_prompt_create: str = ui_defaults.TODO_PROMPT_CREATE
    todo_prompt_modify: str = ui_defaults.TODO_PROMPT_MODIFY
    todo_prompt_implement: str = ui_defaults.TODO_PROMPT_IMPLEMENT
    favorite_flow_ids: list[str] = Field(default_factory=list)
    flow_prompt_sync: str = ui_defaults.FLOW_PROMPT_SYNC
    flow_prompt_create: str = ui_defaults.FLOW_PROMPT_CREATE
    flow_prompt_modify: str = ui_defaults.FLOW_PROMPT_MODIFY

    @field_validator(*ui_defaults.PROMPT_DEFAULTS)
    @classmethod
    def _never_empty(cls, text: str, info: ValidationInfo) -> str:
        """Read the default in place of an empty prompt, which earlier versions could store (S021)."""
        return text if text.strip() else ui_defaults.PROMPT_DEFAULTS[info.field_name]
