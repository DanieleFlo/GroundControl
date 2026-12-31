import GroundControl.Cli
import GroundControl.Frontend

/-!
# GroundControl.Uniformity (`FM011`)

Formal models and proofs for behavior that must not depend on the page or command that shows it:
- **Action Catalog (`THM080`, `THM081` -> `S064`)**:
  Models the closed catalog of dashboard actions. If every button passes the conformance check,
  buttons with the same function have the same style, icon and read-only behavior on every page,
  and an icon identifies one action only.
- **Legacy Counts (`THM082` -> `S064`)**:
  Proves by induction that no sequence of accepted changes increases the number of buttons outside
  the shared control in any file.
- **Outcome Table (`THM083` -> `S065`)**:
  Proves that the CLI and the dashboard report the same result consistently, and that a failure
  never looks like a pending approval.

## Module Connections
- Imports: `GroundControl.Cli` (`FM008`), `GroundControl.Frontend` (`FM007`)
- Formalizes: `S064`, `S065`
- Conformance tests: `tests/test_uniformity.py`
-/

namespace GroundControl.Uniformity

open GroundControl.Cli GroundControl.Frontend

/-! ## 1. Action Catalog (`S064`) -/

inductive ActionRole where
  | primary | secondary | quiet | danger
  deriving DecidableEq, Repr

inductive ActionKind where
  | create | save | run | approve | publish | search
  | add | edit | revise | upload | reset | toggle | postpone | check | complete
  | view | preview | download
  | copy | retry | cancel | previous | next | expand | collapse | pause | resume
  | delete | reject | withdraw
  deriving DecidableEq, Repr

def ActionKind.role : ActionKind → ActionRole
  | .create | .save | .run | .approve | .publish | .search => .primary
  | .add | .edit | .revise | .upload | .reset | .toggle | .postpone => .secondary
  | .check | .complete => .secondary
  | .view | .preview | .download => .secondary
  | .copy | .retry | .cancel | .previous | .next | .expand | .collapse | .pause | .resume => .quiet
  | .delete | .reject | .withdraw => .danger

def ActionKind.icon : ActionKind → String
  | .create => "add"
  | .save => "save"
  | .run => "play_arrow"
  | .approve => "check"
  | .publish => "publish"
  | .search => "search"
  | .add => "playlist_add"
  | .edit => "edit"
  | .revise => "edit_note"
  | .upload => "upload_file"
  | .reset => "restart_alt"
  | .toggle => "power_settings_new"
  | .postpone => "schedule"
  | .check => "health_and_safety"
  | .complete => "done_all"
  | .view => "arrow_forward"
  | .preview => "preview"
  | .download => "download"
  | .copy => "content_copy"
  | .retry => "refresh"
  | .cancel => "close"
  | .previous => "chevron_left"
  | .next => "chevron_right"
  | .expand => "unfold_more"
  | .collapse => "unfold_less"
  | .pause => "pause"
  | .resume => "play_circle"
  | .delete => "delete_outline"
  | .reject => "block"
  | .withdraw => "unpublished"

/-- What an action does to the project, in the terms of the read-only guard (`THM007`). -/
def ActionKind.effect : ActionKind → DashboardAction
  | .search | .view | .preview | .download => .readView
  | .copy | .retry | .cancel | .previous | .next | .expand | .collapse | .pause | .resume => .readView
  | _ => .mutateState

/-- What a user sees of a button, whatever page and toolkit (NiceGUI or JavaScript) drew it. -/
structure Presentation where
  style : ActionRole
  icon : String
  enabled : Bool
  deriving DecidableEq, Repr

def present (readOnly : Bool) (kind : ActionKind) : Presentation :=
  { style := kind.role, icon := kind.icon, enabled := permitDashboardAction readOnly kind.effect }

/-- A button found on a page. Nothing here forces it to follow the catalog. -/
structure Button where
  page : String
  kind : ActionKind
  shown : Presentation
  deriving DecidableEq, Repr

/-- The conformance check over all the buttons of the dashboard. -/
def allConform (readOnly : Bool) (buttons : List Button) : Bool :=
  buttons.all fun b => b.shown == present readOnly b.kind

/-- `THM080` (`S064`): when the check passes, two buttons with the same function look and behave the
    same on any two pages, and in read-only mode a button is enabled exactly when it only reads.

[S064 R03] «SHALL have the same style and icon on every page»
[S064 R05] «every action that changes project data SHALL be disabled with the same explanation or
hidden» -/
theorem same_function_same_presentation (readOnly : Bool) (buttons : List Button)
    (passed : allConform readOnly buttons = true) (a b : Button)
    (ha : a ∈ buttons) (hb : b ∈ buttons) :
    (a.kind = b.kind → a.shown = b.shown) ∧
    (readOnly = true → (a.shown.enabled = true ↔ a.kind.effect = .readView)) := by
  have conform : ∀ x ∈ buttons, x.shown = present readOnly x.kind := by
    simpa [allConform] using passed
  constructor
  · intro same
    rw [conform a ha, conform b hb, same]
  · intro ro
    rw [conform a ha, ro]
    cases h : a.kind.effect <;> simp [present, permitDashboardAction, h]

/-- `THM081` (`S064`): an icon identifies one action, and the danger style always announces an action
    that changes data.

[S064 R04] «Two different action kinds MUST NOT share an icon, and only kinds that remove or
refuse something SHALL use the danger role» -/
theorem icon_identifies_action (a b : ActionKind) :
    (a.icon = b.icon ↔ a = b) ∧ (a.role = .danger → a.effect = .mutateState) := by
  constructor
  · constructor
    · intro same
      cases a <;> cases b <;> first | rfl | (exact absurd same (by decide))
    · rintro rfl
      rfl
  · cases a <;> decide

/-! ## 2. Legacy Counts (`S064`) -/

/-- Number of buttons outside the shared control, by file. Files not recorded count zero. -/
abbrev LegacyCounts := String → Nat

/-- A change is accepted only when no file exceeds its recorded count. -/
def Accepted (recorded current : LegacyCounts) : Prop := ∀ file, current file ≤ recorded file

/-- States reachable by accepted changes, each compared with the one before it. -/
inductive History (start : LegacyCounts) : LegacyCounts → Prop where
  | initial : History start start
  | change {before after : LegacyCounts} :
      History start before → Accepted before after → History start after

/-- `THM082` (`S064`): after any number of accepted changes no file has more legacy buttons than at
    the start, so a file that reached zero, or a new file, stays at zero.

[S064 R07] «IF a dashboard file contains a button outside the shared control»

Not modelled: the test that fails. The model shows that the recorded count of old buttons can only
fall. -/
theorem legacy_never_grows {start current : LegacyCounts} (history : History start current)
    (file : String) :
    current file ≤ start file ∧ (start file = 0 → current file = 0) := by
  have bound : current file ≤ start file := by
    induction history with
    | initial => exact Nat.le_refl _
    | change _ accepted ih => exact Nat.le_trans (accepted file) ih
  exact ⟨bound, fun zero => Nat.le_zero.mp (zero ▸ bound)⟩

/-! ## 3. Outcome Table (`S065`) -/

/-- Dashboard notification types used to report the result of an operation. -/
inductive Tone where
  | positive | warning | negative
  deriving DecidableEq, Repr

def outcomeTone : CliOutcome → Tone
  | .success => .positive
  | .approvalPending => .warning
  | .internalError | .validationError | .verificationFailed => .negative

/-- Registered classes of failure. Each CLI error code belongs to one of them. -/
inductive Failure where
  | missingEntity | rejectedInput | systemFault
  deriving DecidableEq, Repr

def Failure.outcome : Failure → CliOutcome
  | .missingEntity | .systemFault => .internalError
  | .rejectedInput => .validationError

/-- `THM083` (`S065`): the exit code and the notification type of any outcome agree on success and on
    a pending approval, exit codes identify outcomes, and a failure is never reported as either.

[S065 R01] «MUST come from one shared table»
[S065 R03] «A failure MUST NOT use them» -/
theorem adapters_report_same_outcome (o p : CliOutcome) (f : Failure) :
    (o.toExitCode = 0 ↔ outcomeTone o = .positive) ∧
    (o.toExitCode = 3 ↔ outcomeTone o = .warning) ∧
    (o.toExitCode = p.toExitCode ↔ o = p) ∧
    outcomeTone f.outcome = .negative ∧ f.outcome.toExitCode ∈ [1, 2] := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · cases o <;> decide
  · cases o <;> decide
  · cases o <;> cases p <;> decide
  · cases f <;> decide
  · cases f <;> decide

end GroundControl.Uniformity
