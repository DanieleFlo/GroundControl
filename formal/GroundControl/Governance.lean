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
- **Complete Review of a Change (`THM092` -> `S005`)**:
  Proves that the review of a list shows every old and every new entry exactly once, whatever rule
  pairs them, so no difference is hidden and none is invented.
- **Deletion of a New Node (`THM096` -> `S074`)**:
  Proves that a protected node, a parent and an approved proposal are never deleted unasked.
- **Neighbor Review (`THM097` -> `S075`)**:
  Proves that a specification with neighbors becomes active only with a review of its present text
  that answers every neighbor, at its present text, without a duplicate or a conflict.
- **Repeated Neighbor Review (`THM113` -> `S078`)**:
  Proves that a repeated review asks exactly about the neighbors without an answer on their present
  text, and that a verdict about another text never counts.
- **Recorded Changes (`THM120` -> `S084`)**:
  Proves that Live Activity shows a change as direct exactly when the specification was free and no
  approval applied it, so a protected specification never appears as changed directly.

## Module Connections
- Imports: `GroundControl.Core` (`FM001`)
- Formalizes: `S005`, `S006`, `S013`, `S022`, `S062`, `S074`, `S075`, `S078`, `S084`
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
       replay attempt fail with `rejected_not_pending`.

[S005 REQ-01] «SHALL create a pending `ApprovalRequest` and emit a notification instead of
mutating immediately»
[S005 REQ-03] «SHALL mark the proposal stale and reject execution with `REVISION_CONFLICT`» -/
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
    its expected revision matches the live entity revision.

[S006 REQ-01] «SHALL share the identical pending-only and revision-freshness gate» -/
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
       verification is satisfied whenever required, and no human gate is pending.

[S013 REQ-01] «SHALL raise `ValueError` so human gates cannot be bypassed»
[S013 REQ-02] «SHALL reject advancement unless the latest `spec run` passed on the exact current
snapshot» -/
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
    3. `defer` and `dismiss` leave spec coverage counters untouched.

[S022 REQ-01] «SHALL emit a persistent `NotificationEvent(kind='agent_suggestion')`»
[S022 REQ-03] «SHALL automatically materialize a new active leaf `SpecNode` with 0 bindings»
[S022 REQ-04] «create no specification»

Not modelled: the option `backlog`, which the model still calls `defer`. -/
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

/-- [S034 R01] «before resuming implementation» -/
theorem requirement_checkpoint_preserves_gate (p r g : Bool) :
    canResume p r g = true → g = true ∧ (p = true → r = true) := by
  cases p <;> cases r <;> cases g <;> decide

/-- Activation makes a proposal eligible for the ordinary gate, never exempt from it. -/
def canAdvanceTask (proposed activated gatePassed : Bool) :=
  (!proposed || activated) && gatePassed

/-- [S035 R01] «SHALL add a proposed state and explicit activation» -/
theorem proposal_requires_activation_and_gate (p a g : Bool) :
    canAdvanceTask p a g = true ↔ (p = true → a = true) ∧ g = true := by
  cases p <;> cases a <;> cases g <;> decide


/-! ## Browser red evidence (`S047`) -/

def validBrowserRed (feature compileRed targetTestAuthoring frontendOnly nonempty : Bool)
    (exitCode : Int) : Bool :=
  feature && compileRed && targetTestAuthoring && frontendOnly && nonempty && (exitCode != 0)

/-- [S047 R01] «SHALL let feature tasks record a failing browser scenario as compile-red evidence for
frontend-only changes» -/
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
    failing script blocks it whatever the pytest result is.

[S062 R02] «SHALL instruct the agent to run every tests/live_*.py browser script before a commit» -/
theorem commit_requires_every_browser_script (pytestPassed : Bool) (browserScripts : List Bool) :
    (readyToCommit pytestPassed browserScripts = true ↔
      pytestPassed = true ∧ ∀ passed ∈ browserScripts, passed = true) ∧
    (false ∈ browserScripts → readyToCommit pytestPassed browserScripts = false) := by
  constructor
  · simp [readyToCommit]
  · intro h
    cases pytestPassed <;> simp [readyToCommit, h]

/-! ## Reviewing a change item by item (`S005`) -/

/-- The review of one list: each old entry is paired with at most one new entry that is still free,
    whatever rule picks it (same ID, same name or similar text). What stays free is added. -/
def reviewItems {α : Type} [DecidableEq α] (pick : α → List α → Option α) :
    List α → List α → List (Option α × Option α)
  | [], new => new.map fun n => (none, some n)
  | o :: old, new =>
    match pick o new with
    | some n =>
      if n ∈ new then (some o, some n) :: reviewItems pick old (new.erase n)
      else (some o, none) :: reviewItems pick old new
    | none => (some o, none) :: reviewItems pick old new

/-- `THM092` (`S005`): the review shows every old entry once, in order, and every new entry once,
    so no difference can be missing from the page and none can be invented, whatever `pick` does.

[S005 REQ-07] «Every differing field MUST appear in that list» -/
theorem review_shows_every_entry_once {α : Type} [DecidableEq α] (pick : α → List α → Option α)
    (old new : List α) :
    (reviewItems pick old new).filterMap Prod.fst = old ∧
    ((reviewItems pick old new).filterMap Prod.snd).Perm new := by
  induction old generalizing new with
  | nil => constructor <;> simp [reviewItems, List.filterMap_map, Function.comp_def]
  | cons o old ih =>
    unfold reviewItems
    split
    · next n _ =>
      split
      · next free =>
        refine ⟨by simp [(ih (new.erase n)).1], ?_⟩
        simpa using ((ih (new.erase n)).2.cons n).trans (List.perm_cons_erase free).symm
      · exact ⟨by simp [(ih new).1], by simpa using (ih new).2⟩
    · exact ⟨by simp [(ih new).1], by simpa using (ih new).2⟩

/-- What decides whether an agent may delete a node without asking. -/
structure DeletedNode where
  gated : Bool
  created : Nat
  byAgent : Bool
  isProtected : Bool
  hasChildren : Bool
  deriving DecidableEq, Repr

/-- `verified` is the time of the last verified run, if there is one. -/
def deletionAsks (verified : Option Nat) (n : DeletedNode) : Bool :=
  n.gated && !(match verified with
    | none => false
    | some time => decide (time < n.created) && n.byAgent && !n.isProtected && !n.hasChildren)

/-- `THM096` (`S074`):
    1. A gated deletion is unasked only for a node that an agent created after the last verified
       run, that is not protected and has no children;
    2. Before the first verified run every gated deletion asks;
    3. A deletion that needed no approval still needs none.

[S074 R01] «let the author delete a node that was created after the last verified run without an
approval»
[S074 R02] «SHALL still wait for the user» -/
theorem only_new_unprotecting_nodes_are_deleted_unasked (verified : Option Nat) (n : DeletedNode) :
    (n.gated = true → deletionAsks verified n = false →
      (∃ time, verified = some time ∧ time < n.created) ∧
      n.byAgent = true ∧ n.isProtected = false ∧ n.hasChildren = false) ∧
    deletionAsks none n = n.gated ∧
    (n.gated = false → deletionAsks verified n = false) := by
  refine ⟨?_, by simp [deletionAsks], fun h => by simp [deletionAsks, h]⟩
  intro gated unasked
  cases verified with
  | none => simp [deletionAsks, gated] at unasked
  | some time =>
    simp [deletionAsks, gated] at unasked
    exact ⟨⟨time, rfl, unasked.1.1.1⟩, unasked.1.1.2, unasked.1.2, unasked.2⟩

/-- The answer of an author about one neighbor (`S075`). -/
inductive Verdict where
  | distinct | refines | depends | duplicate | conflict
  deriving DecidableEq, Repr

/-- Only these verdicts let a specification become active without the user. -/
def Verdict.harmless : Verdict → Bool
  | .distinct | .refines | .depends => true
  | .duplicate | .conflict => false

/-- A specification with the identity of its text. -/
structure SpecText where
  id : Nat
  text : Nat
  deriving DecidableEq, Repr

structure Answer where
  neighbor : SpecText
  verdict : Verdict
  deriving DecidableEq, Repr

structure Review where
  specText : Nat
  answers : List Answer
  deriving DecidableEq, Repr

/-- A neighbor is settled by an answer about its present text. -/
def settled (r : Review) (n : SpecText) : Bool :=
  r.answers.any fun a => decide (a.neighbor = n) && a.verdict.harmless

/-- Whether the text of a specification may become active. -/
def mayActivate (text : Nat) (neighbors : List SpecText) (review : Option Review) : Bool :=
  neighbors.isEmpty || match review with
    | none => false
    | some r => decide (r.specText = text) && neighbors.all (settled r)

/-- `THM097` (`S075`):
    1. A specification that becomes active has no neighbors, or a review of its present text that
       answers every neighbor, at the neighbor's present text, with a harmless verdict;
    2. Without a review, a specification with neighbors stays inactive;
    3. A review of another text activates nothing while there are neighbors;
    4. A specification without neighbors needs no review.

[S075 REQ-05] «A missing neighbor, an unknown verdict or an empty note MUST be refused»
[S075 REQ-06] «MUST NOT activate anything» -/
theorem no_activation_without_current_review (text : Nat) (neighbors : List SpecText)
    (review : Option Review) :
    (mayActivate text neighbors review = true → neighbors = [] ∨
      ∃ r, review = some r ∧ r.specText = text ∧
        ∀ n ∈ neighbors, ∃ a ∈ r.answers, a.neighbor = n ∧ a.verdict.harmless = true) ∧
    (neighbors ≠ [] → mayActivate text neighbors none = false) ∧
    (∀ r, neighbors ≠ [] → r.specText ≠ text → mayActivate text neighbors (some r) = false) ∧
    mayActivate text [] review = true := by
  refine ⟨?_, ?_, ?_, by simp [mayActivate]⟩
  · intro h
    cases neighbors with
    | nil => exact Or.inl rfl
    | cons n rest =>
      cases review with
      | none => simp [mayActivate] at h
      | some r =>
        refine Or.inr ⟨r, rfl, ?_⟩
        simp only [mayActivate, List.isEmpty_cons, Bool.false_or, Bool.and_eq_true,
          decide_eq_true_eq, List.all_eq_true] at h
        refine ⟨h.1, fun m hm => ?_⟩
        have := h.2 m hm
        simp only [settled, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at this
        exact this
  · intro h
    cases neighbors with
    | nil => exact absurd rfl h
    | cons n rest => simp [mayActivate]
  · intro r h ht
    cases neighbors with
    | nil => exact absurd rfl h
    | cons n rest => simp [mayActivate, ht]

/-- Repeat a review for the present texts: only answers about them are kept (`S078`). -/
def repeated (text : Nat) (neighbors : List SpecText) (r : Review) : Review :=
  { specText := text
    answers := if r.specText = text then
        r.answers.filter fun a => decide (a.neighbor ∈ neighbors)
      else [] }

/-- The neighbors that the author still has to answer. -/
def unanswered (neighbors : List SpecText) (r : Review) : List SpecText :=
  neighbors.filter fun n => !(r.answers.any fun a => decide (a.neighbor = n))

/-- `THM113` (`S078`):
    1. While the text is the same, a repeated review asks exactly about the neighbors that have no
       answer at their present text;
    2. After a change of the text it asks about every neighbor;
    3. Every answer that it keeps was given for the present text, about a present neighbor;
    4. The kept answers alone activate a text only if they were all given for it.

[S078 REQ-01] «keep the verdicts about unchanged neighbors, name the changed neighbors, return their
present full text and ask only about them»
[S078 REQ-03] «An earlier verdict about another text MUST NOT count as an answer» -/
theorem repeated_review_asks_only_what_changed (text : Nat) (neighbors : List SpecText)
    (r : Review) :
    (r.specText = text → ∀ n, n ∈ unanswered neighbors (repeated text neighbors r) ↔
      n ∈ neighbors ∧ ∀ a ∈ r.answers, a.neighbor ≠ n) ∧
    (r.specText ≠ text → unanswered neighbors (repeated text neighbors r) = neighbors) ∧
    (∀ a ∈ (repeated text neighbors r).answers,
      r.specText = text ∧ a ∈ r.answers ∧ a.neighbor ∈ neighbors) ∧
    (neighbors ≠ [] → mayActivate text neighbors (some (repeated text neighbors r)) = true →
      r.specText = text) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro same n
    simp only [unanswered, repeated, same, ite_true, List.mem_filter, Bool.not_eq_true',
      List.any_eq_false, decide_eq_true_eq]
    constructor
    · rintro ⟨hn, h⟩
      exact ⟨hn, fun a ha eq => h a ⟨ha, eq ▸ hn⟩ eq⟩
    · rintro ⟨hn, h⟩
      exact ⟨hn, fun a ha => h a ha.1⟩
  · intro other
    simp [unanswered, repeated, other]
  · intro a ha
    by_cases same : r.specText = text
    · simp only [repeated, same, ite_true, List.mem_filter, decide_eq_true_eq] at ha
      exact ⟨same, ha.1, ha.2⟩
    · simp [repeated, same] at ha
  · intro some_neighbor active
    by_cases same : r.specText = text
    · exact same
    · cases neighbors with
      | nil => exact absurd rfl some_neighbor
      | cons n rest => simp [mayActivate, repeated, settled, same] at active

/-! ## 8. Recorded Changes (`S084`) -/

/-- The two types that Live Activity gives to a change of a specification. -/
inductive RecordedChange where
  | direct
  | approved
  deriving DecidableEq, Repr

/-- The event of a requested change. A change that only asks for an approval has none. -/
def recordedChange (policy : PolicyMode) (byApproval : Bool) : Option RecordedChange :=
  match evaluateSpecMutation policy byApproval with
  | .applied => some (if byApproval then .approved else .direct)
  | _ => none

/-- `THM120` (`S084`): a change is shown as direct exactly when the specification was free and no
    approval applied it, and as approved exactly when an approval applied it. A protected
    specification without an approval has no change to show.

[S084 R02] «A protected specification MUST NOT appear as changed directly by an update that needed
an approval.» -/
theorem protected_change_never_recorded_as_direct (policy : PolicyMode) (byApproval : Bool) :
    (recordedChange policy byApproval = some .direct ↔
      isProtected policy = false ∧ byApproval = false) ∧
    (recordedChange policy byApproval = some .approved ↔ byApproval = true) ∧
    (recordedChange policy byApproval = none ↔ isProtected policy = true ∧ byApproval = false) := by
  unfold recordedChange evaluateSpecMutation
  cases isProtected policy <;> cases byApproval <;> simp

end GroundControl.Governance
