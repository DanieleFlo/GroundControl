import GroundControl.Governance

/-! S044. Valid represents possession of a validated published plan.
Draft saves and link edits preserve this projection. -/
namespace GroundControl.Todos

inductive State where | fresh | planned | completed
  deriving DecidableEq

inductive Step : State → Bool → State → Bool → Prop where
  | publish : Step .fresh false .planned true
  | revise : Step .planned true .planned true
  | withdraw : Step .planned true .fresh false
  | finish : Step .planned true .completed true
  | reopen : Step .completed true .planned true
  | edit (s valid) : Step s valid s valid

inductive Reachable : State → Bool → Prop where
  | create : Reachable .fresh false
  | next {s v t w} : Reachable s v → Step s v t w → Reachable t w

theorem published_iff_planned_or_completed {s v} (h : Reachable s v) :
    v = true ↔ s = .planned ∨ s = .completed := by
  induction h with
  | create => simp
  | next _ step ih => cases step <;> first | exact ih | decide

/- Deletion removes the record from the collection, outside the publication state machine. -/
def afterDelete (s : State) (current submitted : Nat) : Option State :=
  if submitted = current ∧ s ≠ .completed then none else some s

theorem deletion_guard (s : State) (current submitted : Nat) :
    (afterDelete s current submitted = none ↔
      submitted = current ∧ (s = .fresh ∨ s = .planned)) ∧
    (submitted ≠ current ∨ s = .completed → afterDelete s current submitted = some s) := by
  cases s <;> by_cases h : submitted = current <;> simp [afterDelete, h]

/- The CLI reads rendered paths, captions and pins. Editing metadata stays local. -/
structure EvidenceBlock where
  rendered : String
  caption : String
  pins : List (Nat × String)
  strokes : List (List (Int × Int))

def agentEvidence (blocks : List EvidenceBlock) :=
  blocks.map fun b => (b.rendered, b.caption, b.pins)

theorem evidence_independent_of_strokes (blocks : List EvidenceBlock)
    (replace : EvidenceBlock → List (List (Int × Int))) :
    agentEvidence (blocks.map fun b => { b with strokes := replace b }) =
      agentEvidence blocks := by
  simp [agentEvidence, List.map_map, Function.comp_def]

end GroundControl.Todos
