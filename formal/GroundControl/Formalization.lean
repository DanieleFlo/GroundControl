import GroundControl.Graph

/-!
# Lean code connected to specifications (`S077`)

What a declaration uses is a relation between declarations, and the paths along it are those of
`TransReach`. The system walks that relation one step at a time and stops when nothing is new.

Not modelled: how the uses are read from the compiled files, and the names of the declarations.
-/

namespace GroundControl.Formalization

open GroundControl.Graph

variable {α : Type}

/-- One step of the walk: what was seen, and everything that it uses. -/
def grow (uses : α → List α) (seen : List α) : List α :=
  seen ++ seen.flatMap uses

/-- What the walk has seen after some steps, from the uses of one declaration. -/
def walk (uses : α → List α) (start : α) : Nat → List α
  | 0 => uses start
  | steps + 1 => grow uses (walk uses start steps)

/-- The walk ends when another step finds nothing new. -/
def Finished (uses : α → List α) (seen : List α) : Prop :=
  ∀ a ∈ seen, ∀ b ∈ uses a, b ∈ seen

/-- A declaration is reported when it changed, or when the walk from it has seen a change. -/
def reported (changed : α → Bool) (start : α) (seen : List α) : Bool :=
  (start :: seen).any changed

theorem walk_is_reached (uses : α → List α) (start : α) (steps : Nat) :
    ∀ b ∈ walk uses start steps, TransReach (fun a b => b ∈ uses a) start b := by
  induction steps with
  | zero => exact fun b hb => TransReach.single hb
  | succ n ih =>
    intro b hb
    simp only [walk, grow, List.mem_append, List.mem_flatMap] at hb
    rcases hb with hb | ⟨a, ha, hab⟩
    · exact ih b hb
    · exact TransReach.trans (ih a ha) (TransReach.single hab)

theorem walk_starts_with_uses (uses : α → List α) (start : α) (steps : Nat) :
    ∀ b ∈ uses start, b ∈ walk uses start steps := by
  induction steps with
  | zero => exact fun _ hb => hb
  | succ n ih => exact fun b hb => List.mem_append_left _ (ih b hb)

theorem finished_contains_paths {uses : α → List α} {seen : List α} (hEnd : Finished uses seen)
    {a b : α} (path : TransReach (fun a b => b ∈ uses a) a b)
    (hStart : ∀ c ∈ uses a, c ∈ seen) : b ∈ seen := by
  induction path with
  | single h => exact hStart _ h
  | step h _ ih => exact ih (hEnd _ (hStart _ h))

/-- `THM112`: when the walk has ended, a declaration is reported if and only if it changed or rests,
at any distance, on something that changed. Nothing is missed and nothing else is reported.

[S077 REQ-05] «`spec inspect` and `spec run` SHALL report W301 with every theorem that rests on it»

Reading adopted: "rests on" means reaching the changed declaration through the uses that give a
statement its meaning, at any distance. -/
theorem change_reported_exactly (uses : α → List α) (changed : α → Bool) (start : α) (steps : Nat)
    (hEnd : Finished uses (walk uses start steps)) :
    reported changed start (walk uses start steps) = true ↔
      changed start = true ∨
        ∃ d, changed d = true ∧ TransReach (fun a b => b ∈ uses a) start d := by
  simp only [reported, List.any_cons, Bool.or_eq_true, List.any_eq_true]
  constructor
  · rintro (h | ⟨d, hd, hc⟩)
    · exact Or.inl h
    · exact Or.inr ⟨d, hc, walk_is_reached uses start steps d hd⟩
  · rintro (h | ⟨d, hc, path⟩)
    · exact Or.inl h
    · exact Or.inr ⟨d, finished_contains_paths hEnd path (walk_starts_with_uses uses start steps), hc⟩

end GroundControl.Formalization
