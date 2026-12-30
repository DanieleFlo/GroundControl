/-!
# GroundControl.Core (`FM001`)

Foundational algebraic types, conservative policy join-semilattice, verification
check classification, and shared governance/grounding vocabularies.

## Architectural Role (Dual Formalization Trunk)
`GroundControl.Core` is the root module imported by every domain-specific Lean 4
module (`FM002`–`FM008`):

- `GroundControl.Graph` (`FM002`) — policy inheritance, AST bindings, grounding trees
- `GroundControl.Verification` (`FM003`) — `spec run` pipeline & quality gates
- `GroundControl.Storage` (`FM004`) — canonical IR, snapshots, layering, `TSK-` prefixes
- `GroundControl.RetrievalWiki` (`FM005`) — hybrid RRF search & 3-layer LLM Wiki
- `GroundControl.Governance` (`FM006`) — HITL approval gates & workflow state machine
- `GroundControl.Frontend` (`FM007`) — dashboard read-only, bounded pagination, WCAG AA
- `GroundControl.Cli` (`FM008`) — CLI envelopes, static inspect, task filtering

Zero unproven placeholders and zero custom axioms are permitted anywhere under `formal/`.
-/

namespace GroundControl

/-! ## 1. Governance Policy Lattice -/

/-- Governance policy mode attached to a specification, instruction, or formal node. -/
inductive PolicyMode where
  | mutable
  | inherit
  | approval_required
  | immutable
  deriving DecidableEq, Repr

/-- Conservative protection rank:
    `mutable`/`inherit` = 0 (unprotected), `approval_required` = 1, `immutable` = 2. -/
def policyRank : PolicyMode → Nat
  | .mutable           => 0
  | .inherit           => 0
  | .approval_required => 1
  | .immutable         => 2

/-- Conservative join (`⊔`) on `PolicyMode`: always retains the stricter protection rank. -/
def maxPolicy (a b : PolicyMode) : PolicyMode :=
  if policyRank a >= policyRank b then a else b

/-- Predicate indicating whether a node requires human supervision or forbids direct edits. -/
def isProtected : PolicyMode → Bool
  | .approval_required => true
  | .immutable         => true
  | _                  => false

/-- A policy is protected iff its conservative rank is strictly positive (`>= 1`). -/
theorem isProtected_iff_rank_pos (p : PolicyMode) :
    isProtected p = true ↔ policyRank p >= 1 := by
  cases p <;> decide

/-- Left absorption lower bound: `rank(a ⊔ b) >= rank(a)`. -/
theorem maxPolicy_rank_ge_left (a b : PolicyMode) :
    policyRank (maxPolicy a b) >= policyRank a := by
  unfold maxPolicy
  split <;> omega

/-- Right absorption lower bound: `rank(a ⊔ b) >= rank(b)`. -/
theorem maxPolicy_rank_ge_right (a b : PolicyMode) :
    policyRank (maxPolicy a b) >= policyRank b := by
  unfold maxPolicy
  split <;> omega

/-- Exact join-rank equation: `rank(a ⊔ b) = max (rank a) (rank b)`. -/
theorem maxPolicy_rank_eq_max (a b : PolicyMode) :
    policyRank (maxPolicy a b) = max (policyRank a) (policyRank b) := by
  unfold maxPolicy
  split <;> omega

/-- Commutativity of policy join up to protection rank. -/
theorem maxPolicy_rank_comm (a b : PolicyMode) :
    policyRank (maxPolicy a b) = policyRank (maxPolicy b a) := by
  rw [maxPolicy_rank_eq_max, maxPolicy_rank_eq_max]
  omega

/-- Associativity of policy join up to protection rank. -/
theorem maxPolicy_rank_assoc (a b c : PolicyMode) :
    policyRank (maxPolicy (maxPolicy a b) c) = policyRank (maxPolicy a (maxPolicy b c)) := by
  simp only [maxPolicy_rank_eq_max]
  omega

/-- Idempotence of policy join: `a ⊔ a = a`. -/
theorem maxPolicy_idempotent (a : PolicyMode) :
    maxPolicy a a = a := by
  unfold maxPolicy
  simp

/-- Top-element dominance: joining any policy with `immutable` always produces rank 2. -/
theorem maxPolicy_immutable_dominates (p : PolicyMode) :
    policyRank (maxPolicy .immutable p) = 2 := by
  cases p <;> rfl

/-- Monotonicity of protection: if either operand is protected, their join is protected. -/
theorem maxPolicy_preserves_protection (a b : PolicyMode)
    (h : isProtected a = true ∨ isProtected b = true) :
    isProtected (maxPolicy a b) = true := by
  rw [isProtected_iff_rank_pos]
  rcases h with ha | hb
  · rw [isProtected_iff_rank_pos] at ha
    have := maxPolicy_rank_ge_left a b
    omega
  · rw [isProtected_iff_rank_pos] at hb
    have := maxPolicy_rank_ge_right a b
    omega

/-! ## 2. Verification & Binding Statuses -/

/-- Outcome of an individual verification dimension inside `spec run`. -/
inductive CheckStatus where
  | passed
  | failed
  | not_required
  | not_configured
  | blocked
  | stale
  | error
  | cancelled
  deriving DecidableEq, Repr

/-- Whether a check status fails the overall run under the configured `requireLean` policy. -/
def isFailingStatus (requireLean : Bool) : CheckStatus → Bool
  | .failed         => true
  | .error          => true
  | .blocked        => true
  | .cancelled      => true
  | .not_configured => requireLean
  | _               => false

/-- A passing check is never classified as failing regardless of `requireLean`. -/
theorem isFailingStatus_passed_false (requireLean : Bool) :
    isFailingStatus requireLean .passed = false := rfl

/-- `not_configured` fails if and only if Lean verification is required. -/
theorem isFailingStatus_not_configured_iff (requireLean : Bool) :
    isFailingStatus requireLean .not_configured = true ↔ requireLean = true := by
  cases requireLean <;> decide

/-- Static AST resolution outcome for a Python code binding (`S004`). -/
inductive BindingStatus where
  | resolved
  | missing
  | ambiguous
  | error
  deriving DecidableEq, Repr

/-! ## 3. HITL Governance, Workflow & Grounding Vocabularies -/

/-- Lifecycle state of a Human-in-the-Loop approval ticket (`S005`, `S006`). -/
inductive ApprovalStatus where
  | pending
  | approved
  | rejected
  | changes_requested
  | expired
  | cancelled
  deriving DecidableEq, Repr

/-- Categories of gated agent mutations requiring human consent (`S006`). -/
inductive ApprovalCategory where
  | spec_modification
  | formal_modification
  | process_modification
  | workflow_gate
  | agent_decision_request
  deriving DecidableEq, Repr

/-- Execution state of a tracked workflow task (`S013`). -/
inductive WorkflowTaskState where
  | active
  | blocked_on_approval
  | completed
  | cancelled
  deriving DecidableEq, Repr

/-- Structural grounding role in the Trunk-Branch-Leaf specification tree (`S023`). -/
inductive GroundingRole where
  | trunk
  | branch
  | leaf
  | ungrounded
  deriving DecidableEq, Repr

/-- Structural grounding role in the Dual Lean 4 formalization tree (`S014`, `S023`). -/
inductive FormalRole where
  | spec_grounded
  | supporting
  | ungrounded
  deriving DecidableEq, Repr

/-- A project on this computer: what the snapshot certifies, next to data that is only local. -/
structure Workspace (Local : Type) where
  authoritativeDigest : Nat
  localData : Local
  deriving Repr

/-- The snapshot of a project depends on its specifications and code, never on local data. -/
def Workspace.snapshot {Local : Type} (w : Workspace Local) : Nat :=
  w.authoritativeDigest

end GroundControl
