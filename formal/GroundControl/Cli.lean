import GroundControl.Core

/-!
# GroundControl.Cli (`FM008`)

Formal models and proofs for GroundControl's machine-first CLI contract:
- **Deterministic JSON Envelope & Semantic Exit Codes (`THM008` -> `S008`)**:
  Models all semantic CLI outcomes (`success`, `validation`, `approval_pending`,
  `verification_failed`, `internal_error`) and proves `schema_version = 1`, exact exit-code
  mapping, and `exitCode = 0 ↔ ok = true`.
- **Side-Effect-Free `spec inspect` & Independent Coverage Dimensions (`THM020` -> `S020`)**:
  Proves by induction over repeated `spec inspect` invocations that `spec.lock` is never
  modified, and proves independence of Code, Spec Grounding, and Lean Formalization coverage.
- **Read-Only `spec workflow tasks` Filtering (`THM025` -> `S025`)**:
  Models real task list filtering by state and workflow ID, proving lockfile preservation,
  exact filter soundness, subset membership, and length upper bound.
- **Non-Destructive Single-Command Init & Agent Skill Sync (`THM028` -> `S028`)**:
  Models per-file conflict resolution (`warn`, `skip`, `replace`, `append`) across managed
  and custom files, proving that default `warn` mode never overwrites any pre-existing file
  and always emits a per-file warning with actionable remediation commands, `append` mode
  preserves existing user content verbatim as a prefix, and custom non-managed user skills
  are never overwritten even under `replace`.
- **Lean Theorem Validation & Governed Binding Removal (`THM029` -> `S029`)**:
  Models `--lean-theorem` declaration validation on `spec formal create` and policy-gated
  `spec bindings remove`, proving invalid theorem references are rejected and protected or
  immutable specifications never bypass HITL governance.
- **Skill Library Writes (`THM078`, `THM079` -> `S063`)**:
  Models the installed skills as a partial map from destination and folder to content, proving
  that an occupied name or an outdated version changes nothing, and that every write leaves all
  the other skills unchanged.

- **Linked Node Creation (`THM085` -> `S066`)**:
  Models a create command that checks every link target first, proving that a refused command
  changes nothing and that no accepted command leaves an edge to a missing node.

## Module Connections
- Imports: `GroundControl.Core` (`FM001`)
- Formalizes: `S008`, `S020`, `S025`, `S028`, `S029`, `S055`, `S056`, `S057`, `S059`, `S060`, `S063`, `S066`
-/

namespace GroundControl.Cli

open GroundControl

/-! ## 1. Machine-First CLI Envelope & Semantic Exit Codes (`S008`) -/

/-- Semantic CLI execution outcomes mapped to deterministic process exit codes. -/
inductive CliOutcome where
  | success
  | internalError
  | validationError
  | approvalPending
  | verificationFailed
  deriving DecidableEq, Repr

def CliOutcome.isOk : CliOutcome → Bool
  | .success => true
  | _        => false

def CliOutcome.toExitCode : CliOutcome → Nat
  | .success            => 0
  | .internalError      => 1
  | .validationError    => 2
  | .approvalPending    => 3
  | .verificationFailed => 4

structure CliResponse where
  schemaVersion : Nat
  ok : Bool
  exitCode : Nat
  deriving DecidableEq, Repr

def buildCliResponse (outcome : CliOutcome) : CliResponse :=
  { schemaVersion := 1, ok := outcome.isOk, exitCode := outcome.toExitCode }

/-- `THM008` (`S008`): Every machine-first CLI envelope emits `schema_version = 1`, maps
    `exitCode = 0` strictly iff `ok = true`, maps `approvalPending` to exit code `3`, and maps
    `verificationFailed` to exit code `4` (`S056`).

[S008 REQ-01] «SHALL emit a structured JSON envelope with `schema_version = 1`»
[S008 REQ-02] «SHALL map `ok = true` strictly to exit code 0»
[S056 R01] «SHALL exit with code 4 when RunRecord.ok is false» -/
theorem cli_envelope_well_formed (outcome : CliOutcome) :
    (buildCliResponse outcome).schemaVersion = 1 ∧
    ((buildCliResponse outcome).exitCode = 0 ↔ (buildCliResponse outcome).ok = true) ∧
    (buildCliResponse .approvalPending).exitCode = 3 ∧
    (buildCliResponse .verificationFailed).exitCode = 4 := by
  unfold buildCliResponse
  cases outcome <;> simp [CliOutcome.isOk, CliOutcome.toExitCode]

/-- Outcome of `spec node update` after an accepted patch, by whether it still waits for approval. -/
def nodeUpdateOutcome (pending : Bool) : CliOutcome :=
  if pending then .approvalPending else .success

/-- `THM068` (`S059`): `spec node update` exits with code `3` exactly while its change is pending
    approval, and with code `0` once it is applied.

[S059 R01] «SHALL exit with code 3 from node update whenever the change is queued for approval» -/
theorem node_update_exit_code_reports_pending (pending : Bool) :
    ((nodeUpdateOutcome pending).toExitCode = 3 ↔ pending = true) ∧
    ((nodeUpdateOutcome pending).toExitCode = 0 ↔ pending = false) := by
  cases pending <;> simp [nodeUpdateOutcome, CliOutcome.toExitCode]

/-- `spec node update` on a node at `revision`: the patch is checked before the node is compared. -/
def nodeUpdate {Node : Type} [DecidableEq Node] (accepted keys : List String)
    (before after : Node) (revision : Nat) : CliOutcome × Nat :=
  if keys.all accepted.contains then
    (.success, if before = after then revision else revision + 1)
  else
    (.validationError, revision)

/-- `THM073` (`S060`): a patch with an unknown key fails and keeps the revision; an accepted patch
    adds a revision exactly when it changes the node.

[S060 R01] «SHALL fail with a clear error when a patch has unknown top-level keys, and do not
create a revision when the diff is empty» -/
theorem node_update_checks_keys_and_changes {Node : Type} [DecidableEq Node]
    (accepted keys : List String) (before after : Node) (revision : Nat) :
    ((∃ key ∈ keys, key ∉ accepted) →
      nodeUpdate accepted keys before after revision = (.validationError, revision)) ∧
    ((∀ key ∈ keys, key ∈ accepted) →
      (nodeUpdate accepted keys before after revision).1 = .success ∧
      ((nodeUpdate accepted keys before after revision).2 = revision ↔ before = after)) := by
  constructor
  · rintro ⟨key, member, unknown⟩
    have rejected : ¬ (keys.all accepted.contains = true) := by
      intro all
      exact unknown (by simpa using List.all_eq_true.mp all key member)
    simp only [nodeUpdate, ite_eq_right rejected]
  · intro known
    have passed : keys.all accepted.contains = true :=
      List.all_eq_true.mpr fun key member => by simpa using known key member
    simp only [nodeUpdate, ite_eq_left passed]
    by_cases same : before = after <;> simp [same]

/-! ## 2. Side-Effect-Free `spec inspect` & Three-Dimension Coverage (`S020`) -/

structure WorkspaceLock where
  lockSnapshot : Option String
  deriving DecidableEq, Repr

/-- `spec inspect` performs read-only static diagnostics without mutating `spec.lock`. -/
def runStaticInspect (w : WorkspaceLock) : WorkspaceLock × Bool :=
  (w, false)

/-- Repeat `spec inspect` `n` times sequentially. -/
def repeatStaticInspect : Nat → WorkspaceLock → WorkspaceLock
  | 0,     w => w
  | n + 1, w => repeatStaticInspect n (runStaticInspect w).1

/-- Three independent coverage percentages (basis points, `10000 = 100.00%`). -/
structure ThreeDimensionCoverage where
  codeSymbolPct100 : Nat
  specGroundingPct100 : Nat
  leanFormalPct100 : Nat
  deriving DecidableEq, Repr

/-- `THM020` (`S020`):
    1. Any number `n` of `spec inspect` runs leaves `spec.lock` completely unchanged and
       never replaces `spec run` (`replacesSpecRun = false`);
    2. Code symbol coverage, Spec->Code grounding, and Lean formalization coverage are
       tracked as three independent dimensions (100% code coverage never masks 0% Lean coverage).

[S020 REQ-01] «MUST NOT mutate `.spec/spec.lock`»
[S020 REQ-02] «SHALL separately report Code->Spec symbol coverage, Spec->Code tree grounding, and
Lean->Spec formal coverage» -/
theorem inspect_preserves_lock_and_separates_coverage (n : Nat) (w : WorkspaceLock) :
    repeatStaticInspect n w = w ∧
    (runStaticInspect w).2 = false ∧
    (∀ codePct specPct leanPct : Nat, ∃ c : ThreeDimensionCoverage,
      c.codeSymbolPct100 = codePct ∧
      c.specGroundingPct100 = specPct ∧
      c.leanFormalPct100 = leanPct) := by
  refine ⟨?_, rfl, ?_⟩
  · induction n generalizing w with
    | zero => rfl
    | succ k ih =>
      simp only [repeatStaticInspect, runStaticInspect]
      exact ih w
  · intro codePct specPct leanPct
    exact ⟨{
      codeSymbolPct100 := codePct
      specGroundingPct100 := specPct
      leanFormalPct100 := leanPct
    }, rfl, rfl, rfl⟩

/-! ## 3. Read-Only `spec workflow tasks` Query & Filter Soundness (`S025`) -/

structure TaskSummary where
  id : String
  workflowId : String
  state : WorkflowTaskState
  deriving DecidableEq, Repr

structure TaskFilter where
  stateFilter : Option WorkflowTaskState
  workflowFilter : Option String
  deriving DecidableEq, Repr

/-- Predicate matching a task summary against optional `--state` and `--workflow` filters. -/
def matchesTaskFilter (flt : TaskFilter) (t : TaskSummary) : Bool :=
  let stateOk := match flt.stateFilter with
    | none   => true
    | some s => t.state == s
  let wfOk := match flt.workflowFilter with
    | none   => true
    | some w => t.workflowId == w
  stateOk && wfOk

/-- Pure read-only query model for `spec workflow tasks`: filters tasks without touching `spec.lock`. -/
def listWorkflowTasks (lock : WorkspaceLock) (tasks : List TaskSummary) (flt : TaskFilter) :
    WorkspaceLock × List TaskSummary :=
  (lock, tasks.filter (matchesTaskFilter flt))

/-- `THM025` (`S025`): `spec workflow tasks` is strictly read-only (preserves `spec.lock`),
    returns a subset of the repository's tasks whose length never exceeds the input list,
    and every returned task satisfies both optional filters.

[S025 REQ-01] «without mutating `.spec/spec.lock` or any task state»

Not modelled: the command itself, which was retired. The property holds for the service that still
lists the records. -/
theorem workflow_tasks_listing_read_only
    (lock : WorkspaceLock) (tasks : List TaskSummary) (flt : TaskFilter) :
    (listWorkflowTasks lock tasks flt).1 = lock ∧
    (listWorkflowTasks lock tasks flt).2.length ≤ tasks.length ∧
    (∀ t ∈ (listWorkflowTasks lock tasks flt).2,
      t ∈ tasks ∧ matchesTaskFilter flt t = true) := by
  unfold listWorkflowTasks
  refine ⟨rfl, List.length_filter_le _ _, ?_⟩
  intro t ht
  exact List.mem_filter.mp ht

/-! ## 4. Non-Destructive Single-Command Init & Agent Skill Sync (`S028`) -/

/-- Conflict handling policy for files materialized by `groundcontrol init` and `spec skills sync`. -/
inductive ConflictMode where
  | warn
  | skip
  | replace
  | append
  deriving DecidableEq, Repr

/-- Per-file entry considered during initialization or skill synchronization. -/
structure InitFileEntry where
  path : String
  existsOnDisk : Bool
  managedByGroundControl : Bool
  existingContent : String
  generatedContent : String
  deriving DecidableEq, Repr

/-- Structured conflict warning emitted whenever an existing file is preserved under `warn` mode. -/
structure InitConflictWarning where
  path : String
  suggestedCommands : List String
  deriving DecidableEq, Repr

/-- Outcome of applying `ConflictMode` to a single target file. -/
structure InitFileResult where
  path : String
  finalContent : String
  overwritten : Bool
  warning : Option InitConflictWarning
  deriving DecidableEq, Repr

/-- Deterministic non-destructive file resolution rule mirroring `GroundControlEngine.init_project`
    and `SkillService.sync_skills`. Custom user files (`managedByGroundControl = false`) are
    never overwritten even when `replace` is requested. -/
def resolveInitFile (mode : ConflictMode) (entry : InitFileEntry) : InitFileResult :=
  if !entry.existsOnDisk then
    { path := entry.path
      finalContent := entry.generatedContent
      overwritten := false
      warning := none }
  else
    match mode with
    | .warn =>
      { path := entry.path
        finalContent := entry.existingContent
        overwritten := false
        warning := some {
          path := entry.path
          suggestedCommands := [
            "groundcontrol init --agents-mode append",
            "groundcontrol init --agents-mode replace"
          ]
        } }
    | .skip =>
      { path := entry.path
        finalContent := entry.existingContent
        overwritten := false
        warning := none }
    | .append =>
      { path := entry.path
        finalContent := entry.existingContent ++ "\n\n" ++ entry.generatedContent
        overwritten := false
        warning := none }
    | .replace =>
      if entry.managedByGroundControl then
        { path := entry.path
          finalContent := entry.generatedContent
          overwritten := true
          warning := none }
      else
        { path := entry.path
          finalContent := entry.existingContent
          overwritten := false
          warning := some {
            path := entry.path
            suggestedCommands := ["keep custom user file untouched"]
          } }

/-- `THM028` (`S028`): Non-destructive initialization and skill synchronization safety:
    1. Under default `ConflictMode.warn`, every pre-existing file is preserved byte-for-byte
       (`finalContent = existingContent`, `overwritten = false`) and emits a dedicated warning
       carrying at least one actionable remediation command;
    2. Under `ConflictMode.append`, pre-existing file content is preserved verbatim as a prefix;
    3. Missing files are always materialized with `generatedContent` and zero warnings;
    4. Custom non-managed user skills (`managedByGroundControl = false`) are never overwritten
       under any `ConflictMode`, including `replace`.

[S028 R03] «SHALL NOT overwrite that file and SHALL emit a per-file structured warning containing
explicit remediation commands» -/
theorem init_non_destructive_conflict_safety (entry : InitFileEntry) :
    (entry.existsOnDisk = true →
      let r := resolveInitFile .warn entry
      r.finalContent = entry.existingContent ∧
      r.overwritten = false ∧
      ∃ w, r.warning = some w ∧ w.path = entry.path ∧ 0 < w.suggestedCommands.length) ∧
    (entry.existsOnDisk = true →
      (resolveInitFile .append entry).finalContent =
        entry.existingContent ++ "\n\n" ++ entry.generatedContent ∧
      (resolveInitFile .append entry).overwritten = false) ∧
    (entry.existsOnDisk = false → ∀ mode : ConflictMode,
      (resolveInitFile mode entry).finalContent = entry.generatedContent ∧
      (resolveInitFile mode entry).warning = none) ∧
    (entry.managedByGroundControl = false → ∀ mode : ConflictMode,
      (resolveInitFile mode entry).overwritten = false) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hExists
    simp [resolveInitFile, hExists]
  · intro hExists
    simp [resolveInitFile, hExists]
  · intro hMissing mode
    simp [resolveInitFile, hMissing]
  · intro hCustom mode
    cases hEx : entry.existsOnDisk
    · simp [resolveInitFile, hEx]
    · cases mode <;> simp [resolveInitFile, hEx, hCustom]

/-! ## 5. Lean Theorem Validation & Governed Binding Removal (`S029`) -/

/-- Outcome of evaluating `spec bindings remove` against the bound specification's effective policy. -/
inductive BindingRemoveDecision where
  | removed
  | pendingApproval
  | forbiddenImmutable
  deriving DecidableEq, Repr

/-- Validate optional `--lean-theorem` argument against whether the theorem declaration
    actually exists in the target `.lean` file. -/
def validateLeanTheoremDecl (leanTheorem : Option String) (declPresent : Bool) : Bool :=
  match leanTheorem with
  | none   => true
  | some _ => declPresent

/-- Policy gate for `spec bindings remove`: respects conservative effective policy inheritance. -/
def evaluateBindingRemove (policy : PolicyMode) : BindingRemoveDecision :=
  if policy = .immutable then .forbiddenImmutable
  else if isProtected policy then .pendingApproval
  else .removed

/-- `THM029` (`S029`):
    1. When `--lean-theorem` is supplied to `spec formal create`, validation succeeds strictly iff
       the corresponding Lean `theorem` declaration exists in the target file;
    2. `spec bindings remove` strictly forbids removal on `immutable` specs, strictly gates
       `approval_required` specs behind HITL approval, and allows direct removal only when
       effective policy is unprotected (`mutable` or `inherit`).

[S029 R01] «SHALL validate that the declared Lean 4 theorem exists in the target file»
[S029 R02] «queue HITL approval (exit code 3) for approval_required specs, and reject removal on
immutable specs» -/
theorem formal_create_and_binding_remove_policy_soundness
    (thmName : String) (declPresent : Bool) (pol : PolicyMode) :
    (validateLeanTheoremDecl (some thmName) declPresent = true ↔ declPresent = true) ∧
    (evaluateBindingRemove .immutable = .forbiddenImmutable) ∧
    (evaluateBindingRemove .approval_required = .pendingApproval) ∧
    (evaluateBindingRemove pol = .removed ↔ (pol = .mutable ∨ pol = .inherit)) := by
  refine ⟨?_, rfl, rfl, ?_⟩
  · simp [validateLeanTheoremDecl]
  · cases pol <;> simp [evaluateBindingRemove, isProtected]


/-! ## Windows output and verification fallback (`S045`, `S050`) -/

/-- [S045 R01] «preserve valid non-ASCII text in redirected output» -/
theorem utf8_json_wire_roundtrip (rendered : String) :
    String.fromUTF8? rendered.toUTF8 = some rendered := by
  cases rendered with
  | ofByteArray bytes valid => simp [String.fromUTF8?, String.toUTF8, valid]

inductive VerificationRoute where
  | uv | venv
  deriving DecidableEq, Repr

def verificationRoute (cacheWritable venvAvailable : Bool) : Option VerificationRoute :=
  if cacheWritable then some .uv else if venvAvailable then some .venv else none

/-- [S050 R01] «running the project .venv executables directly or setting a writable UV_CACHE_DIR» -/
theorem verification_fallback_avoids_unwritable_cache (venvAvailable : Bool) :
    verificationRoute false venvAvailable ≠ some .uv ∧
    (verificationRoute false venvAvailable = some .venv ↔ venvAvailable = true) := by
  cases venvAvailable <;> simp [verificationRoute]

/-! ## Skill library writes (`S063`) -/

/-- One installed copy: its destination (`.agents/skills` or `.claude/skills`) and its folder. -/
structure SkillKey where
  target : String
  folder : String
  deriving DecidableEq, Repr

/-- Content of each installed skill; `none` when the folder does not exist. -/
abbrev SkillLibrary := SkillKey → Option String

/-- Writes offered by the Skills page. `add` covers create, install and import; `edit` also
    covers restore. `edit` and `delete` carry the digest of the version that the user saw. -/
inductive SkillWrite where
  | add (key : SkillKey) (content : String)
  | edit (key : SkillKey) (seen content : String)
  | delete (key : SkillKey) (seen : String)

def SkillWrite.key : SkillWrite → SkillKey
  | .add key _ => key
  | .edit key _ _ => key
  | .delete key _ => key

def setSkill (library : SkillLibrary) (key : SkillKey) (value : Option String) : SkillLibrary :=
  fun other => if other = key then value else library other

/-- The library after a write; a rejected write returns the library as it was. -/
def applySkillWrite (digest : String → String) (library : SkillLibrary) : SkillWrite → SkillLibrary
  | .add key content =>
    if (library key).isSome then library else setSkill library key (some content)
  | .edit key seen content =>
    if (library key).map digest = some seen then setSkill library key (some content) else library
  | .delete key seen =>
    if (library key).map digest = some seen then setSkill library key none else library

/-- `THM078` (`S063`): adding to an occupied key, or editing and deleting with an outdated digest,
    leaves the whole library unchanged.

[S063 R03] «SHALL fail and leave it unchanged»
[S063 R04] «SHALL write nothing and ask to reload» -/
theorem rejected_skill_writes_change_nothing
    (digest : String → String) (library : SkillLibrary) (key : SkillKey) (seen content : String) :
    ((library key).isSome = true → applySkillWrite digest library (.add key content) = library) ∧
    ((library key).map digest ≠ some seen →
      applySkillWrite digest library (.edit key seen content) = library ∧
      applySkillWrite digest library (.delete key seen) = library) := by
  refine ⟨?_, ?_⟩
  · intro occupied
    simp [applySkillWrite, occupied]
  · intro stale
    exact ⟨ite_eq_right stale, ite_eq_right stale⟩

/-- `THM079` (`S063`): every write, accepted or rejected, leaves all the other skills unchanged,
    including the copy with the same name in the other destination.

[S063 R06] «SHALL remove its whole folder in that destination only» -/
theorem skill_write_preserves_other_skills
    (digest : String → String) (library : SkillLibrary) (write : SkillWrite) (other : SkillKey)
    (different : other ≠ write.key) :
    applySkillWrite digest library write other = library other := by
  cases write <;> simp only [SkillWrite.key] at different <;>
    simp only [applySkillWrite] <;> split <;> simp [setSkill, different]

/-! ## Linked node creation (`S066`) -/

structure LinkedNodes where
  nodes : List String
  edges : List (String × String)

/-- `spec node create` and `spec formal create`: all link targets are checked before saving.
    A target is an existing node or the new node itself. -/
def createLinked (g : LinkedNodes) (id : String) (links : List String) : LinkedNodes :=
  if id ∉ g.nodes ∧ ∀ link ∈ links, link ∈ id :: g.nodes then
    { nodes := id :: g.nodes, edges := links.map (fun link => (id, link)) ++ g.edges }
  else g

def LinkedNodes.WellLinked (g : LinkedNodes) : Prop :=
  ∀ edge ∈ g.edges, edge.1 ∈ g.nodes ∧ edge.2 ∈ g.nodes

/-- `THM085` (`S066`): a missing link target leaves everything unchanged, and no create command
    ever produces an edge to a node that does not exist.

[S066 R01] «SHALL check the parent, --formalizes and --depends-on targets before saving, so that a
failed command leaves no node» -/
theorem create_checks_links_first (g : LinkedNodes) (id : String) (links : List String) :
    ((∃ link ∈ links, link ∉ id :: g.nodes) → createLinked g id links = g) ∧
    (g.WellLinked → (createLinked g id links).WellLinked) := by
  constructor
  · rintro ⟨link, member, missing⟩
    exact ite_eq_right fun accepted => missing (accepted.2 link member)
  · intro well
    unfold createLinked
    split
    · rename_i accepted
      intro edge member
      rcases List.mem_append.mp member with new | old
      · obtain ⟨link, isLink, rfl⟩ := List.mem_map.mp new
        exact ⟨List.mem_cons_self, accepted.2 link isLink⟩
      · exact ⟨List.mem_cons_of_mem _ (well edge old).1, List.mem_cons_of_mem _ (well edge old).2⟩
    · exact well

end GroundControl.Cli
