import GroundControl.Frontend

/-!
# GroundControl.Settings (`FM012`)

Formal models and proofs for the settings pages:
- **Settings Pages (`THM093` -> `S072`)**:
  Models the seven pages and the settings shown on each. Every setting is on exactly one page, and
  no page is empty.
- **Accepted Changes (`THM094` -> `S072`)**:
  Models a sequence of changes, each with the value its author had seen. Personal changes never
  touch the project configuration, a read-only dashboard never changes it, and a protection becomes
  weaker only through a confirmed change.

## Module Connections
- Imports: `GroundControl.Frontend` (`FM007`)
- Formalizes: `S072`
- Conformance tests: `tests/test_settings.py`
-/

namespace GroundControl.Settings

open GroundControl.Frontend

/-! ## 1. Settings Pages (`S072`) -/

inductive Page where
  | appearance | views | prompts | general | verification | governance | semantic
  deriving DecidableEq, Repr

inductive Setting where
  | darkMode
  | diffMode | diffShowUnchanged | searchMode | reportView | reportFormat | activityHiddenTypes
  | todoPromptCreate | todoPromptModify | todoPromptImplement
  | flowPromptSync | flowPromptCreate | flowPromptModify
  | projectName | description | docsDir | formalDir | manageAgentsMd | schemaVersion
  | requireLean | requireSddSchema | requireTodoTraceability | requireNeighborReview
  | complexityLimit | testing
  | requiredCoveragePaths | requiredCoverageExtensions | requireBehaviorCoverage
  | defaultPolicy | approvalModes | exclusions
  | embedding
  deriving DecidableEq, Repr

/-- The settings that a page shows, in reading order. -/
def Page.settings : Page → List Setting
  | .appearance => [.darkMode]
  | .views => [.diffMode, .diffShowUnchanged, .searchMode, .reportView, .reportFormat,
               .activityHiddenTypes]
  | .prompts => [.todoPromptCreate, .todoPromptModify, .todoPromptImplement,
                 .flowPromptSync, .flowPromptCreate, .flowPromptModify]
  | .general => [.projectName, .description, .docsDir, .formalDir, .manageAgentsMd, .schemaVersion]
  | .verification => [.requireLean, .requireSddSchema, .requireTodoTraceability, .requireNeighborReview,
                      .complexityLimit, .testing, .requiredCoveragePaths, .requiredCoverageExtensions,
                      .requireBehaviorCoverage]
  | .governance => [.defaultPolicy, .approvalModes, .exclusions]
  | .semantic => [.embedding]

/-- Personal pages are saved on this computer; the others belong to the project. -/
def Page.personal : Page → Bool
  | .appearance | .views | .prompts => true
  | _ => false

/-- The page on which the user finds a setting. -/
def Setting.page : Setting → Page
  | .darkMode => .appearance
  | .diffMode | .diffShowUnchanged | .searchMode | .reportView | .reportFormat
  | .activityHiddenTypes => .views
  | .todoPromptCreate | .todoPromptModify | .todoPromptImplement => .prompts
  | .flowPromptSync | .flowPromptCreate | .flowPromptModify => .prompts
  | .projectName | .description | .docsDir | .formalDir | .manageAgentsMd | .schemaVersion => .general
  | .requireLean | .requireSddSchema | .requireTodoTraceability | .requireNeighborReview
  | .complexityLimit => .verification
  | .testing | .requiredCoveragePaths | .requiredCoverageExtensions
  | .requireBehaviorCoverage => .verification
  | .defaultPolicy | .approvalModes | .exclusions => .governance
  | .embedding => .semantic

theorem shown_iff (s : Setting) (p : Page) : s ∈ p.settings ↔ s.page = p := by
  cases s <;> cases p <;> decide

/-- `THM093` (`S072`): every setting is on exactly one page, once, and every page has a setting.

[S072 R04] «MUST be on exactly one settings page» -/
theorem setting_has_exactly_one_page (s : Setting) (p q : Page) :
    (∃ r : Page, s ∈ r.settings) ∧ (s ∈ p.settings → s ∈ q.settings → p = q) ∧
    p.settings.Nodup ∧ p.settings ≠ [] := by
  refine ⟨⟨s.page, (shown_iff s _).mpr rfl⟩, ?_, ?_, ?_⟩
  · intro hp hq
    exact ((shown_iff s p).mp hp).symm.trans ((shown_iff s q).mp hq)
  · cases p <;> decide
  · cases p <;> decide

/-! ## 2. Accepted Changes (`S072`) -/

/-- Stored values. For a protection, a higher number is stricter. -/
abbrev Values := Setting → Nat

structure State where
  preferences : Values
  config : Values

structure Change where
  setting : Setting
  personal : Bool
  /-- The value shown to the user when the change was started. -/
  seen : Nat
  value : Nat
  confirmed : Bool

def Values.set (v : Values) (s : Setting) (n : Nat) : Values :=
  fun t => if t = s then n else v t

/-- A project change is accepted on a writable dashboard, when nobody changed the value meanwhile,
    and, if it is weaker, only after a confirmation. -/
def accepted (readOnly : Bool) (st : State) (c : Change) : Bool :=
  permitDashboardAction readOnly .mutateState && (st.config c.setting == c.seen) &&
    (c.confirmed || decide (st.config c.setting ≤ c.value))

def step (readOnly : Bool) (st : State) (c : Change) : State :=
  if c.personal then { st with preferences := st.preferences.set c.setting c.value }
  else if accepted readOnly st c then { st with config := st.config.set c.setting c.value }
  else st

def run (readOnly : Bool) (st : State) (changes : List Change) : State :=
  changes.foldl (step readOnly) st

theorem step_keeps_config (readOnly : Bool) (st : State) (c : Change)
    (h : c.personal = true ∨ readOnly = true) : (step readOnly st c).config = st.config := by
  unfold step
  split
  · rfl
  · rcases h with personal | ro
    · contradiction
    · simp [accepted, ro, permitDashboardAction]

theorem step_unconfirmed (readOnly : Bool) (st : State) (c : Change)
    (h : c.confirmed = false) (s : Setting) :
    st.config s ≤ (step readOnly st c).config s := by
  unfold step
  split
  · exact Nat.le_refl _
  · split
    · rename_i ok
      simp only [accepted, h, Bool.false_or, Bool.and_eq_true, decide_eq_true_eq] at ok
      simp only [Values.set]
      split
      · rename_i same
        exact same ▸ ok.2
      · exact Nat.le_refl _
    · exact Nat.le_refl _

/-- `THM094` (`S072`): over any sequence of changes, personal changes and a read-only dashboard leave
    the project configuration as it was, and without a confirmation no protection becomes weaker.

[S072 R12] «MUST NOT store it without a confirmation»
[S072 R14] «project settings SHALL be readable and their controls disabled» -/
theorem changes_respect_the_project (readOnly : Bool) (changes : List Change) (st : State) :
    ((∀ c ∈ changes, c.personal = true ∨ readOnly = true) →
      (run readOnly st changes).config = st.config) ∧
    ((∀ c ∈ changes, c.confirmed = false) →
      ∀ s, st.config s ≤ (run readOnly st changes).config s) := by
  induction changes generalizing st with
  | nil => exact ⟨fun _ => rfl, fun _ _ => Nat.le_refl _⟩
  | cons c rest ih =>
    constructor
    · intro h
      have later := (ih (step readOnly st c)).1 fun d hd => h d (List.mem_cons_of_mem _ hd)
      exact later.trans (step_keeps_config readOnly st c (h c List.mem_cons_self))
    · intro h s
      have first := step_unconfirmed readOnly st c (h c List.mem_cons_self) s
      exact Nat.le_trans first ((ih (step readOnly st c)).2 (fun d hd => h d (List.mem_cons_of_mem _ hd)) s)

end GroundControl.Settings
