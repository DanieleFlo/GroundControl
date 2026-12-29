import GroundControl.Core

/-!
# GroundControl.Governance (`FM006`)

Formal models and proofs for Human-in-the-Loop governance and workflow safety:
- **Protected Specification Gate & Replay Impossibility (`THM005` -> `S005`)**:
  Proves protected specs never mutate without an approved fresh ticket, stale proposals
  are rejected with `REVISION_CONFLICT`, and once an approval is executed it transitions to
  `.approved` so double-execution/replay is impossible.
- **Unified Multi-Category Freshness Gate (`THM006` -> `S006`)**:
  Proves category-independence and the exact biconditional `executed ↔ pending ∧ expectedRev = currentRev`.
- **Non-Bypassable Workflow State Machine (`THM013` -> `S013`)**:
  Proves all three workflow safety invariants AND the exact necessary-and-sufficient condition
  for `.advanced`.
- **Agent Suggestions & Automatic Spec Materialization (`THM022` -> `S022`)**:
  Models repository grounding counts (`totalSpecs`, `groundedSpecs`) and proves that every
  `spec suggest` reaches the frontend AND that approving with `"implement"` strictly increases
  ungrounded specifications by 1 until code bindings are registered.

## Module Connections
- Imports: `GroundControl.Core` (`FM001`)
- Formalizes: `S005`, `S006`, `S013`, `S022`, `S062`
- Conformance tests: `tests/test_lean_conformance.py` (`T001`)
-/

namespace GroundControl.Governance

open GroundControl

/-! ## 1. HITL Approval Gates & Replay Impossibility (`S005`, `S006`) -/

inductive MutationOutcome where
  | applied
  | pending_approval
  | rejected_immutable
  deriving DecidableEq, Repr

/-- Evaluate a requested mutation against the node's effective policy and approval ticket. -/
def evaluateSpecMutation (effectivePolicy : PolicyMode) (hasApprovedFreshTicket : Bool) :
    MutationOutcome :=
  if isProtected effectivePolicy then
    if hasApprovedFreshTicket then .applied else .pending_approval
  else
    .applied

inductive ApprovalExecResult where
  | executed
  | rejected_not_pending
  | rejected_revision_conflict
  deriving DecidableEq, Repr

/-- Deterministic approval execution gate shared across all `ApprovalCategory` values. -/
def executeApproval (_cat : ApprovalCategory) (status : ApprovalStatus)
    (expectedRev currentRev : Nat) : ApprovalExecResult :=
  if status != .pending then .rejected_not_pending
  else if expectedRev != currentRev then .rejected_revision_conflict
  else .executed

/-- Resulting ticket status after attempting approval execution. -/
def nextApprovalStatus (cat : ApprovalCategory) (status : ApprovalStatus)
    (expectedRev currentRev : Nat) : ApprovalStatus :=
  match executeApproval cat status expectedRev currentRev with
  | .executed => .approved
  | _         => status

/-- `THM005` (`S005`):
    1. Protected specifications never apply directly without an approved fresh ticket;
    2. Revision drift (`expectedRev ≠ currentRev`) always yields `rejected_revision_conflict`;
    3. Executing a fresh pending approval transitions it to `.approved`, making any second
       replay attempt fail with `rejected_not_pending`. -/
theorem protected_spec_mutation_gated (p : PolicyMode) (hp : isProtected p = true)
    (cat : ApprovalCategory) (expRev curRev : Nat) (hdrift : expRev ≠ curRev) :
    evaluateSpecMutation p false = .pending_approval ∧
    executeApproval cat .pending expRev curRev = .rejected_revision_conflict ∧
    executeApproval cat (nextApprovalStatus cat .pending curRev curRev) curRev curRev =
      .rejected_not_pending := by
  unfold evaluateSpecMutation nextApprovalStatus
  simp [executeApproval, hp, hdrift]

/-- `THM006` (`S006`): All HITL approval categories share the exact same freshness gate
    (category-invariant behavior) and execute if and only if the ticket is `.pending` and
    its expected revision matches the live entity revision. -/
theorem all_hitl_categories_share_freshness_gate (cat cat2 : ApprovalCategory)
    (status : ApprovalStatus) (expRev curRev : Nat) :
    executeApproval cat status expRev curRev = executeApproval cat2 status expRev curRev ∧
    (executeApproval cat status expRev curRev = .executed ↔
      status = .pending ∧ expRev = curRev) := by
  constructor
  · rfl
  · unfold executeApproval
    cases status <;> simp

/-! ## 2. Non-Bypassable Workflow State Machine (`S013`) -/

structure WorkflowTransitionInput where
  taskState : WorkflowTaskState
  stageHasHumanGate : Bool
  stageRequiresVerifiedRun : Bool
  workspaceIsVerified : Bool
  deriving DecidableEq, Repr

inductive TransitionOutcome where
  | advanced
  | blocked_for_human_approval
  | rejected_already_blocked
  | rejected_unverified
  deriving DecidableEq, Repr

/-- Evaluate a workflow stage transition request against active state, verified gate, and human gate. -/
def evaluateWorkflowTransition (inp : WorkflowTransitionInput) : TransitionOutcome :=
  if inp.taskState != .active then .rejected_already_blocked
  else if inp.stageRequiresVerifiedRun && !inp.workspaceIsVerified then .rejected_unverified
  else if inp.stageHasHumanGate then .blocked_for_human_approval
  else .advanced

/-- `THM013` (`S013`): Workflow gates are strictly non-bypassable:
    1. A `blocked_on_approval` task is always rejected;
    2. An unverified workspace cannot cross a `require_verified_run` gate;
    3. A `human_gate` stage never advances without pausing for human approval;
    4. Exact advancement biconditional: `.advanced` occurs iff the task is `.active`,
       verification is satisfied whenever required, and no human gate is pending. -/
theorem workflow_gates_non_bypassable (inp : WorkflowTransitionInput) :
    (inp.taskState = .blocked_on_approval →
      evaluateWorkflowTransition inp = .rejected_already_blocked) ∧
    (inp.taskState = .active → inp.stageRequiresVerifiedRun = true →
      inp.workspaceIsVerified = false →
      evaluateWorkflowTransition inp = .rejected_unverified) ∧
    (inp.taskState = .active → inp.stageHasHumanGate = true →
      evaluateWorkflowTransition inp ≠ .advanced) ∧
    (evaluateWorkflowTransition inp = .advanced ↔
      inp.taskState = .active ∧
      (inp.stageRequiresVerifiedRun = false ∨ inp.workspaceIsVerified = true) ∧
      inp.stageHasHumanGate = false) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hBlk; unfold evaluateWorkflowTransition; simp [hBlk]
  · intro hAct hReq hUnv; unfold evaluateWorkflowTransition; simp [hAct, hReq, hUnv]
  · intro hAct hGate
    unfold evaluateWorkflowTransition
    cases inp.stageRequiresVerifiedRun <;> cases inp.workspaceIsVerified <;> simp [hAct, hGate]
  · unfold evaluateWorkflowTransition
    cases inp.taskState <;>
    cases inp.stageRequiresVerifiedRun <;>
    cases inp.workspaceIsVerified <;>
    cases inp.stageHasHumanGate <;> simp

/-! ## 3. Agent Suggestions & Auto-Spec Materialization (`S022`) -/

inductive SuggestionChannel where
  | approval_queue
  | notification_drawer
  deriving DecidableEq, Repr

/-- Channel routing for `spec suggest`. -/
def deliverSuggestion (requestApproval : Bool) : SuggestionChannel :=
  if requestApproval then .approval_queue else .notification_drawer

inductive SuggestionDecision where
  | implement
  | defer
  | dismiss
  deriving DecidableEq, Repr

/-- Aggregate spec grounding counters before/after resolving an `agent_decision_request`. -/
structure SpecCoverageCounters where
  totalSpecs : Nat
  groundedSpecs : Nat
  deriving DecidableEq, Repr

def SpecCoverageCounters.ungroundedSpecs (c : SpecCoverageCounters) : Nat :=
  c.totalSpecs - c.groundedSpecs

/-- Executing a human decision on an approved agent suggestion (`S022`):
    choosing `implement` immediately materializes an ungrounded leaf specification node,
    so `totalSpecs` increments by 1 while `groundedSpecs` remains unchanged until code
    bindings are implemented. -/
def applySuggestionDecision (c : SpecCoverageCounters) :
    SuggestionDecision → SpecCoverageCounters
  | .implement => { totalSpecs := c.totalSpecs + 1, groundedSpecs := c.groundedSpecs }
  | .defer     => c
  | .dismiss   => c

/-- `THM022` (`S022`):
    1. Every `spec suggest` reaches the frontend dashboard via `approval_queue` or
       `notification_drawer` (never silently dropped);
    2. Approving a suggestion with `implement` strictly increases ungrounded specs by 1
       (immediately surfacing as `< 100%` grounding in `spec coverage` / `spec audit`);
    3. `defer` and `dismiss` leave spec coverage counters untouched. -/
theorem suggestion_always_reaches_frontend
    (requestApproval : Bool) (c : SpecCoverageCounters) (hvalid : c.groundedSpecs ≤ c.totalSpecs) :
    (deliverSuggestion requestApproval = .approval_queue ∨
      deliverSuggestion requestApproval = .notification_drawer) ∧
    (applySuggestionDecision c .implement).ungroundedSpecs = c.ungroundedSpecs + 1 ∧
    (applySuggestionDecision c .defer).ungroundedSpecs = c.ungroundedSpecs ∧
    (applySuggestionDecision c .dismiss).ungroundedSpecs = c.ungroundedSpecs := by
  refine ⟨?_, ?_, rfl, rfl⟩
  · cases requestApproval <;> simp [deliverSuggestion]
  · unfold applySuggestionDecision SpecCoverageCounters.ungroundedSpecs
    dsimp only
    omega

/-- A requirement checkpoint adds a prerequisite without relaxing the original gate. -/
def canResume (pending recorded gatePassed : Bool) :=
  (!pending || recorded) && gatePassed

theorem requirement_checkpoint_preserves_gate (p r g : Bool) :
    canResume p r g = true → g = true ∧ (p = true → r = true) := by
  cases p <;> cases r <;> cases g <;> decide

/-- Activation makes a proposal eligible for the ordinary gate, never exempt from it. -/
def canAdvanceTask (proposed activated gatePassed : Bool) :=
  (!proposed || activated) && gatePassed

theorem proposal_requires_activation_and_gate (p a g : Bool) :
    canAdvanceTask p a g = true ↔ (p = true → a = true) ∧ g = true := by
  cases p <;> cases a <;> cases g <;> decide


/-! ## Browser red evidence (`S047`) -/

def validBrowserRed (feature compileRed targetTestAuthoring frontendOnly nonempty : Bool)
    (exitCode : Int) : Bool :=
  feature && compileRed && targetTestAuthoring && frontendOnly && nonempty && (exitCode != 0)

theorem browser_red_evidence_requires_failed_frontend_scenario
    (feature compileRed targetTestAuthoring frontendOnly nonempty : Bool) (exitCode : Int) :
    validBrowserRed feature compileRed targetTestAuthoring frontendOnly nonempty exitCode = true ↔
    feature = true ∧ compileRed = true ∧ targetTestAuthoring = true ∧ frontendOnly = true ∧
      nonempty = true ∧ exitCode ≠ 0 := by
  simp [validBrowserRed, Bool.and_eq_true, and_assoc]

/-! ## Pre-commit evidence includes the browser scripts (`S062`) -/

/-- The evidence that `commit_and_push` asks for before a commit: the pytest suite, and one
    result for each `tests/live_*.py` script, which pytest does not run. -/
def readyToCommit (pytestPassed : Bool) (browserScripts : List Bool) : Bool :=
  pytestPassed && browserScripts.all id

/-- `S062`: a commit is ready exactly when pytest and every browser script pass, so one
    failing script blocks it whatever the pytest result is. -/
theorem commit_requires_every_browser_script (pytestPassed : Bool) (browserScripts : List Bool) :
    (readyToCommit pytestPassed browserScripts = true ↔
      pytestPassed = true ∧ ∀ passed ∈ browserScripts, passed = true) ∧
    (false ∈ browserScripts → readyToCommit pytestPassed browserScripts = false) := by
  constructor
  · simp [readyToCommit]
  · intro h
    cases pytestPassed <;> simp [readyToCommit, h]

end GroundControl.Governance
