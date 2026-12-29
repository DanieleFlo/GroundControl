import GroundControl.Core

/-!
# Audit Reminders
Module Connections
Imports: GroundControl.Core
Formalizes: the audit reminder timer (due rule, reset, postpone) and its isolation from the snapshot.
Time is measured in seconds and change points in integer hundredths. The ledger only grows, so its
running total plays the same role for changes as the clock does for time.
-/
namespace GroundControl.Audits

structure Reminder where
  key : Nat
  everySeconds : Option Nat
  everyPoints : Option Nat
  resetAt : Nat
  resetTotal : Nat
  postponedUntil : Option Nat
  deriving DecidableEq, Repr

/-- A limit that is not configured is never reached. -/
def reached (limit : Option Nat) (amount : Nat) : Bool :=
  match limit with
  | none => false
  | some bound => decide (bound ≤ amount)

def postponed (r : Reminder) (now : Nat) : Bool :=
  match r.postponedUntil with
  | none => false
  | some limit => decide (now < limit)

def due (r : Reminder) (now total : Nat) : Bool :=
  (reached r.everySeconds (now - r.resetAt) || reached r.everyPoints (total - r.resetTotal))
    && !postponed r now

theorem reached_iff (limit : Option Nat) (amount : Nat) :
    reached limit amount = true ↔ ∃ bound, limit = some bound ∧ bound ≤ amount := by
  cases limit <;> simp [reached]

theorem due_iff_limit_reached_and_not_postponed (r : Reminder) (now total : Nat) :
    due r now total = true ↔
      ((∃ s, r.everySeconds = some s ∧ s ≤ now - r.resetAt) ∨
        (∃ p, r.everyPoints = some p ∧ p ≤ total - r.resetTotal)) ∧
      (∀ limit, r.postponedUntil = some limit → limit ≤ now) := by
  have hp : postponed r now = false ↔ ∀ limit, r.postponedUntil = some limit → limit ≤ now := by
    unfold postponed
    cases r.postponedUntil <;> simp
  simp [due, reached_iff, hp]

theorem reached_mono {limit : Option Nat} {a b : Nat} (hab : a ≤ b)
    (h : reached limit a = true) : reached limit b = true := by
  rw [reached_iff] at *
  obtain ⟨bound, hl, hb⟩ := h
  exact ⟨bound, hl, Nat.le_trans hb hab⟩

theorem due_is_monotone (r : Reminder) {now later total more : Nat}
    (ht : now ≤ later) (hp : total ≤ more) (h : due r now total = true) :
    due r later more = true := by
  rw [due_iff_limit_reached_and_not_postponed] at *
  obtain ⟨hlimit, hpost⟩ := h
  refine ⟨?_, fun l hl => Nat.le_trans (hpost l hl) ht⟩
  rcases hlimit with ⟨s, hs, hb⟩ | ⟨p, hs, hb⟩
  · exact Or.inl ⟨s, hs, by omega⟩
  · exact Or.inr ⟨p, hs, by omega⟩

/-- Restart one reminder at the current time and ledger total. -/
def reset (r : Reminder) (now total : Nat) : Reminder :=
  { r with resetAt := now, resetTotal := total, postponedUntil := none }

def resetByKey (key now total : Nat) (reminders : List Reminder) : List Reminder :=
  reminders.map fun r => if r.key = key then reset r now total else r

theorem reset_zeroes_only_its_target (key now total : Nat) (reminders : List Reminder)
    (r : Reminder) (hr : r ∈ resetByKey key now total reminders) :
    (r.key = key → now - r.resetAt = 0 ∧ total - r.resetTotal = 0 ∧ r.postponedUntil = none) ∧
    (r.key ≠ key → r ∈ reminders) := by
  simp only [resetByKey, List.mem_map] at hr
  obtain ⟨old, hold, rfl⟩ := hr
  by_cases h : old.key = key
  · simp [h, reset]
  · simp [h, hold]

/-- Local reminder data is stored next to the authoritative repository state. -/
structure Workspace where
  authoritativeDigest : Nat
  reminders : List Reminder
  deriving Repr

def snapshot (w : Workspace) : Nat := w.authoritativeDigest

def changeReminders (w : Workspace) (change : List Reminder → List Reminder) : Workspace :=
  { w with reminders := change w.reminders }

theorem reminders_leave_snapshot_unchanged (w : Workspace)
    (change : List Reminder → List Reminder) :
    snapshot (changeReminders w change) = snapshot w := by
  rfl

end GroundControl.Audits
