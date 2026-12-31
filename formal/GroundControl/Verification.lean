import GroundControl.Core

/-!
# GroundControl.Verification (`FM003`)

Formal models and proofs for GroundControl's unified verification pipeline and
100% quality gates:
- **Unified `spec run` & Lockfile Atomicity (`THM002` -> `S002`)**:
  Models all independent verification checks, snapshot stability, and lockfile updates.
  Proves that `spec.lock` is ONLY updated when tests, structure, bindings, diagnostics,
  snapshot stability, and required Lean checks all pass — and failed runs preserve the prior lock.
- **100% Coverage & Zero-Warning Quality Gate (`THM016` -> `S016`)**:
  Proves the full biconditional between passing the quality gate and having zero uncovered
  required symbols, 100.00% statement coverage, zero `ResourceWarning`s, zero Ruff issues,
  and passing E2E & EU accessibility tests.

## Module Connections
- Imports: `GroundControl.Core` (`FM001`)
- Formalizes: `S002`, `S016`, `S043`, `S044`, `S067`, `S068`, `S070`
- Conformance tests: `tests/test_lean_conformance.py` (`T001`)
-/

namespace GroundControl.Verification

open GroundControl

/-! ## 1. Unified Verification Run & `spec.lock` Safety (`S002`) -/

/-- Complete record of one `spec run` execution. -/
structure VerificationRun where
  requireLean : Bool
  applicationTests : CheckStatus
  structureCheck : CheckStatus
  bindingsCheck : CheckStatus
  leanBuild : CheckStatus
  requiredProofs : CheckStatus
  axiomPolicy : CheckStatus
  hasErrorDiag : Bool
  snapshotBefore : String
  snapshotAfter : String
  deriving DecidableEq, Repr

/-- Workspace snapshot remained unchanged throughout the verification run. -/
def VerificationRun.snapshotStable (r : VerificationRun) : Bool :=
  r.snapshotBefore == r.snapshotAfter

/-- Authoritative pass predicate matching `SpecCompiler.run()`. -/
def VerificationRun.overallOk (r : VerificationRun) : Bool :=
  let coreOk :=
    r.applicationTests == .passed &&
    r.structureCheck == .passed &&
    r.bindingsCheck == .passed
  let leanOk :=
    if r.requireLean then
      r.leanBuild == .passed &&
      r.requiredProofs == .passed &&
      r.axiomPolicy == .passed
    else
      !isFailingStatus false r.leanBuild &&
      !isFailingStatus false r.requiredProofs &&
      !isFailingStatus false r.axiomPolicy
  coreOk && leanOk && !r.hasErrorDiag && r.snapshotStable

/-- Persistent `spec.lock` snapshot state. -/
structure LockState where
  verifiedSnapshot : Option String
  deriving DecidableEq, Repr

/-- Applying a run to `spec.lock` updates the verified snapshot if and only if `overallOk = true`. -/
def applyRunToLock (lock : LockState) (r : VerificationRun) : LockState :=
  if r.overallOk then { verifiedSnapshot := some r.snapshotAfter } else lock

/-- Whether the workspace at `currentSnapshot` is currently verified against `lock`. -/
def isWorkspaceVerified (lock : LockState) (currentSnapshot : String) : Bool :=
  lock.verifiedSnapshot == some currentSnapshot

/-- A failed run never overwrites or corrupts the previously verified `spec.lock`. -/
theorem failed_run_preserves_previous_lock (lock : LockState) (r : VerificationRun)
    (hfail : r.overallOk = false) :
    applyRunToLock lock r = lock := by
  unfold applyRunToLock
  simp [hfail]

/-- Any workspace edit that changes the snapshot immediately invalidates verified status. -/
theorem snapshot_drift_invalidates_verified (lock : LockState) (r : VerificationRun)
    (newSnap : String) (hok : r.overallOk = true) (hdrift : newSnap ≠ r.snapshotAfter) :
    isWorkspaceVerified (applyRunToLock lock r) newSnap = false := by
  unfold applyRunToLock isWorkspaceVerified
  simp [hok, Ne.symm hdrift]

/-- `THM002` (`S002`): A passing unified verification run guarantees:
    1. Application tests, IR structure, and AST bindings all passed;
    2. Zero error diagnostics were emitted;
    3. The workspace snapshot stayed identical before and after the run;
    4. When `requireLean = true`, Lean build, required proofs, and axiom policy all passed;
    5. Applying the run locks `snapshotAfter` as verified.

[S002 REQ-02] «MUST NOT update `.spec/spec.lock`»
[S002 REQ-03] «SHALL require `lean_build`, `required_proofs`, and `axiom_policy` to pass before
updating `.spec/spec.lock`» -/
theorem verified_run_requires_passing_tests (lock : LockState) (r : VerificationRun)
    (hok : r.overallOk = true) :
    r.applicationTests = .passed ∧
    r.structureCheck = .passed ∧
    r.bindingsCheck = .passed ∧
    r.hasErrorDiag = false ∧
    r.snapshotBefore = r.snapshotAfter ∧
    (r.requireLean = true →
      r.leanBuild = .passed ∧ r.requiredProofs = .passed ∧ r.axiomPolicy = .passed) ∧
    isWorkspaceVerified (applyRunToLock lock r) r.snapshotBefore = true := by
  unfold VerificationRun.overallOk VerificationRun.snapshotStable at hok
  simp only [Bool.and_eq_true, beq_iff_eq, Bool.not_eq_true'] at hok
  rcases hok with ⟨⟨⟨⟨⟨hTests, hStruct⟩, hBind⟩, hLean⟩, hNoErr⟩, hSnap⟩
  refine ⟨hTests, hStruct, hBind, hNoErr, hSnap, ?_, ?_⟩
  · intro hReq
    rw [hReq] at hLean
    simp only [ite_true, Bool.and_eq_true, beq_iff_eq] at hLean
    exact ⟨hLean.1.1, hLean.1.2, hLean.2⟩
  · unfold applyRunToLock isWorkspaceVerified
    have hok' : r.overallOk = true := by
      unfold VerificationRun.overallOk VerificationRun.snapshotStable
      simp only [Bool.and_eq_true, beq_iff_eq, Bool.not_eq_true']
      exact ⟨⟨⟨⟨⟨hTests, hStruct⟩, hBind⟩, hLean⟩, hNoErr⟩, hSnap⟩
    simp [hok', hSnap]

/-! ## 2. 100% Coverage & Zero-Warning Quality Gate (`S016`) -/

/-- Aggregate repository quality metrics checked before release/commit. -/
structure QualityGate where
  totalSymbols : Nat
  coveredSymbols : Nat
  statementPct100 : Nat
  resourceWarnings : Nat
  ruffErrors : Nat
  accessibilityPassed : Bool
  e2ePassed : Bool
  deriving DecidableEq, Repr

/-- Exact quality gate predicate (`statementPct100 = 10000` represents `100.00%`). -/
def QualityGate.passes (q : QualityGate) : Bool :=
  q.totalSymbols > 0 &&
  q.coveredSymbols == q.totalSymbols &&
  q.statementPct100 == 10000 &&
  q.resourceWarnings == 0 &&
  q.ruffErrors == 0 &&
  q.accessibilityPassed &&
  q.e2ePassed

/-- `THM016` (`S016`): Full biconditional characterization of the repository quality gate
    (assuming `coveredSymbols ≤ totalSymbols`): the gate passes if and only if there is at
    least one required symbol, zero symbols are uncovered, statement coverage is `100.00%`,
    zero `ResourceWarning`s and zero Ruff issues exist, and both EU accessibility and E2E
    UX suites pass.

[S016 REQ-01] «MUST achieve 100.00% pytest statement coverage»
[S016 REQ-03] «MUST all pass with zero errors» -/
theorem full_coverage_iff_zero_uncovered (q : QualityGate)
    (hbound : q.coveredSymbols ≤ q.totalSymbols) :
    q.passes = true ↔
      q.totalSymbols > 0 ∧
      q.totalSymbols - q.coveredSymbols = 0 ∧
      q.statementPct100 = 10000 ∧
      q.resourceWarnings = 0 ∧
      q.ruffErrors = 0 ∧
      q.accessibilityPassed = true ∧
      q.e2ePassed = true := by
  unfold QualityGate.passes
  simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq]
  constructor
  · intro ⟨⟨⟨⟨⟨⟨hPos, hCov⟩, hStmt⟩, hWarn⟩, hRuff⟩, hA11y⟩, hE2E⟩
    exact ⟨hPos, by omega, hStmt, hWarn, hRuff, hA11y, hE2E⟩
  · intro ⟨hPos, hZero, hStmt, hWarn, hRuff, hA11y, hE2E⟩
    refine ⟨⟨⟨⟨⟨⟨hPos, ?_⟩, hStmt⟩, hWarn⟩, hRuff⟩, hA11y⟩, hE2E⟩
    omega

/-- THM030: a stable semantic snapshot alone cannot certify changed test inputs. -/
def verificationCurrent (saved current : Nat × Nat) : Bool :=
  saved.1 == current.1 && saved.2 == current.2

/-- [S030 R01] «Mark verification stale when it changes» -/
theorem changed_inputs_invalidate (s t a b : Nat) (changed : a ≠ b) :
    verificationCurrent (s, a) (t, b) = false := by
  simp [verificationCurrent, changed]

/-- THM031: every required test file needs positive, complete evidence. -/
def evidenceAccepted (passed skipped failed : Nat) : Bool :=
  decide (passed > 0) && skipped == 0 && failed == 0

/-- [S031 R01] «report missing or skipped evidence separately» -/
theorem incomplete_evidence_rejected (p s f : Nat)
    (incomplete : p = 0 ∨ s > 0 ∨ f > 0) : evidenceAccepted p s f = false := by
  simp [evidenceAccepted]
  omega

/-- THM032: score in sixtieths of a point. Equality is allowed. -/
def fileCost (lines specs complexity : Nat) := 3 * lines + 180 * specs + 10 * complexity

/-- [S020 R9] «SHALL reject scores above the configured limit» -/
theorem complexity_gate_monotone (l s c l' s' c' limit : Nat)
    (hl : l ≤ l') (hs : s ≤ s') (hc : c ≤ c')
    (blocked : fileCost l s c > limit * 60) : fileCost l' s' c' > limit * 60 := by
  unfold fileCost at *
  omega

/-- Number of files in a folder whose exact score, in sixtieths of a point, is above the limit. -/
def filesAbove (limit : Nat) (costs : List Nat) : Nat :=
  costs.countP (fun cost => decide (cost > limit * 60))

/-- `THM086` (`S067`): the count of a folder is the sum over its parts, and a higher limit
    never puts more files above it.

[S067 R01] «number of files above the limit» -/
theorem files_above_additive_antitone (limit limit' : Nat) (inner outer : List Nat)
    (raised : limit ≤ limit') :
    filesAbove limit (inner ++ outer) = filesAbove limit inner + filesAbove limit outer ∧
    filesAbove limit' inner ≤ filesAbove limit inner := by
  refine ⟨by simp [filesAbove, List.countP_append], ?_⟩
  unfold filesAbove
  apply List.countP_mono_left
  intro cost _ above
  simp only [decide_eq_true_eq] at above ⊢
  omega

/-- `THM087` (`S067`): the mean of a folder lies between its minimum and its maximum,
    stated without division.

[S067 R01] «count, mean, population standard deviation, median, minimum, maximum»

Not modelled: the median and the deviation. -/
theorem folder_mean_bounded (low high : Nat) (costs : List Nat)
    (bounded : ∀ cost ∈ costs, low ≤ cost ∧ cost ≤ high) :
    low * costs.length ≤ costs.sum ∧ costs.sum ≤ high * costs.length := by
  induction costs with
  | nil => simp
  | cons head tail ih =>
    have first := bounded head (by simp)
    have rest := ih (fun cost member => bounded cost (by simp [member]))
    simp only [List.length_cons, List.sum_cons, Nat.mul_add, Nat.mul_one]
    omega

/-- `THM041` (`S041`): Pytest command detection attaches JUnit XML conformance evidence
    whenever the runner and command represent pytest, never duplicates an existing
    `--junitxml` option, and rejects unrecognized runners cleanly. -/
def pytestEvidenceAttached (runnerIsPytest hasPytestToken : Bool) : Bool :=
  runnerIsPytest && hasPytestToken

def shouldAppendJunitFlag (runnerIsPytest hasPytestToken hasExistingJunit : Bool) : Bool :=
  pytestEvidenceAttached runnerIsPytest hasPytestToken && !hasExistingJunit

/-- [S041 R01] «without duplicating existing --junitxml or junit_family options»
[S041 R02] «testing.command is not recognized as pytest» -/
theorem pytest_junit_attachment_sound (runnerIsPytest hasPytestToken hasExistingJunit : Bool) :
    (runnerIsPytest = true → hasPytestToken = true →
      pytestEvidenceAttached runnerIsPytest hasPytestToken = true) ∧
    (hasExistingJunit = true →
      shouldAppendJunitFlag runnerIsPytest hasPytestToken hasExistingJunit = false) ∧
    ((runnerIsPytest = false ∨ hasPytestToken = false) →
      pytestEvidenceAttached runnerIsPytest hasPytestToken = false) := by
  cases runnerIsPytest <;> cases hasPytestToken <;> cases hasExistingJunit <;>
    simp [pytestEvidenceAttached, shouldAppendJunitFlag]

/-! ## 3. Backward-Chaining Traceability Gate (`E504`, `S002` / `S043` / `S044`) -/

/-- Operational Todo lifecycle states tracked by the E504 traceability gate. -/
inductive TodoLifecycle
  | new
  | planned
  | failed
  | completed
  deriving DecidableEq, Repr

/-- Plan task execution states tracked by the E504 traceability gate. -/
inductive PlanTaskState
  | pending
  | in_progress
  | blocked
  | done
  | failed
  | cancelled
  deriving DecidableEq, Repr

/-- Minimal projection of a Todo plan task for traceability reasoning. -/
structure TraceableTask where
  state : PlanTaskState
  specIds : List String
  deriving DecidableEq, Repr

/-- Minimal projection of an operational Todo for traceability reasoning. -/
structure TraceableTodo where
  lifecycle : TodoLifecycle
  tasks : List TraceableTask
  deriving DecidableEq, Repr

/-- Only `planned` and `failed` Todos are open for active traceability coverage. -/
def isOpenTodo (t : TraceableTodo) : Bool :=
  t.lifecycle == .planned || t.lifecycle == .failed

/-- Only `in_progress` and `done` plan tasks actively cover declared specification IDs. -/
def isActiveTask (task : TraceableTask) : Bool :=
  task.state == .in_progress || task.state == .done

/-- Whether one Todo actively covers specification `sid`. -/
def todoCoversSpec (todo : TraceableTodo) (sid : String) : Bool :=
  isOpenTodo todo && todo.tasks.any (fun t => isActiveTask t && t.specIds.contains sid)

/-- Whether any open Todo actively covers specification `sid`. -/
def trackedByOpenTodo (todos : List TraceableTodo) (sid : String) : Bool :=
  todos.any (fun todo => todoCoversSpec todo sid)

/-- Impacted specifications lacking active Todo coverage when the E504 gate is active. -/
def untrackedSpecs
    (requireTraceability hasVerifiedBaseline : Bool)
    (impactedSpecs : List String)
    (todos : List TraceableTodo) : List String :=
  if requireTraceability && hasVerifiedBaseline then
    impactedSpecs.filter (fun sid => !trackedByOpenTodo todos sid)
  else
    []

/-- Whether the E504 backward-chaining traceability check passes. -/
def traceabilityGatePasses
    (requireTraceability hasVerifiedBaseline : Bool)
    (impactedSpecs : List String)
    (todos : List TraceableTodo) : Bool :=
  (untrackedSpecs requireTraceability hasVerifiedBaseline impactedSpecs todos).isEmpty

/-- `THM063` (`S002`, `S043`, `S044`): Soundness of the E504 backward-chaining gate:
    1. When disabled or without a verified lockfile baseline, E504 never blocks.
    2. When enabled with a verified baseline, E504 passes iff every impacted spec is
       covered by an `in_progress` or `done` task in an open (`planned`/`failed`) Todo.
    3. `new` and `completed` Todos never satisfy active E504 coverage.
    4. `pending`, `blocked`, `failed`, and `cancelled` tasks never satisfy active coverage.

[S002 REQ-04] «for every impacted specification not declared in spec_ids of at least one
in_progress or done PlanTask within an open (planned or failed) Todo»
[S044 R24] «consumed by the E504 backward-chaining traceability gate» -/
theorem backward_chaining_traceability_sound
    (requireTraceability hasVerifiedBaseline : Bool)
    (impactedSpecs : List String)
    (todos : List TraceableTodo) :
    ((requireTraceability = false ∨ hasVerifiedBaseline = false) →
      traceabilityGatePasses requireTraceability hasVerifiedBaseline impactedSpecs todos = true) ∧
    (requireTraceability = true → hasVerifiedBaseline = true →
      (traceabilityGatePasses requireTraceability hasVerifiedBaseline impactedSpecs todos = true ↔
        ∀ sid ∈ impactedSpecs, trackedByOpenTodo todos sid = true)) ∧
    (∀ todo sid, (todo.lifecycle = .new ∨ todo.lifecycle = .completed) →
      todoCoversSpec todo sid = false) ∧
    (∀ task, (task.state = .pending ∨ task.state = .blocked ∨
              task.state = .failed ∨ task.state = .cancelled) →
      isActiveTask task = false) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hOff
    cases hOff with
    | inl hReq => simp [traceabilityGatePasses, untrackedSpecs, hReq]
    | inr hBase => simp [traceabilityGatePasses, untrackedSpecs, hBase]
  · intro hReq hBase
    simp [traceabilityGatePasses, untrackedSpecs, hReq, hBase, List.filter_eq_nil_iff]
  · intro todo sid hLife
    cases hLife with
    | inl hNew => simp [todoCoversSpec, isOpenTodo, hNew]
    | inr hDone => simp [todoCoversSpec, isOpenTodo, hDone]
  · intro task hState
    rcases hState with hP | hB | hF | hC
    · simp [isActiveTask, hP]
    · simp [isActiveTask, hB]
    · simp [isActiveTask, hF]
    · simp [isActiveTask, hC]

/-! ## Static scan of Lean files (`S068`) -/

/-- Lean source as the static scan sees it: words of code, and comments or plain strings. -/
inductive LeanToken where
  | code (word : String)
  | ignored (content : String)
  deriving DecidableEq, Repr

/-- The scan reads only the words of code. -/
def codeWords (tokens : List LeanToken) : List String :=
  tokens.filterMap fun
    | .code word => some word
    | .ignored _ => none

/-- A file reports `word` (`sorry` for E302, `axiom` for E303) when it appears in its code. -/
def reports (word : String) (tokens : List LeanToken) : Bool :=
  (codeWords tokens).contains word

/-- `THM089` (`S068`): a comment never changes what is reported, whatever it contains, while
    the same word in code is always reported.

[S068 R03] «SHALL ignore comments and plain string text when it searches formal files for sorry,
admit, native_decide and axiom» -/
theorem lean_scan_ignores_only_comments
    (word content : String) (before after : List LeanToken) :
    reports word (before ++ .ignored content :: after) = reports word (before ++ after) ∧
    reports word (before ++ .code word :: after) = true := by
  constructor <;> simp [reports, codeWords]

/-- Combine file costs in sixtieths and the specifications returned by untrackedSpecs. -/
def verificationCodes (limit : Nat) (costs : List Nat) (untracked : List String) : List String :=
  (costs.filter (fun cost => decide (cost > limit * 60))).map (fun _ => "E506") ++
  untracked.map (fun _ => "E504")

/-- THM091 (S070): each code identifies its own failure, even when both checks fail.

[S070 R01] «SHALL keep E504 for Todo traceability, assign file complexity a distinct unused
diagnostic code» -/
theorem independent_verification_diagnostics
    (limit : Nat) (costs : List Nat) (untracked : List String) :
    ("E506" ∈ verificationCodes limit costs untracked ↔ ∃ cost ∈ costs, cost > limit * 60) ∧
    ("E504" ∈ verificationCodes limit costs untracked ↔ untracked ≠ []) := by
  cases untracked <;> simp [verificationCodes]

end GroundControl.Verification
