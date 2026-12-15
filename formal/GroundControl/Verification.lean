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
- Formalizes: `S002`, `S016`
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
    5. Applying the run locks `snapshotAfter` as verified. -/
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
    UX suites pass. -/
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

theorem changed_inputs_invalidate (s t a b : Nat) (changed : a ≠ b) :
    verificationCurrent (s, a) (t, b) = false := by
  simp [verificationCurrent, changed]

/-- THM031: every required test file needs positive, complete evidence. -/
def evidenceAccepted (passed skipped failed : Nat) : Bool :=
  decide (passed > 0) && skipped == 0 && failed == 0

theorem incomplete_evidence_rejected (p s f : Nat)
    (incomplete : p = 0 ∨ s > 0 ∨ f > 0) : evidenceAccepted p s f = false := by
  simp [evidenceAccepted]
  omega

/-- THM032: score in sixtieths of a point. Equality is allowed. -/
def fileCost (lines specs complexity : Nat) := 3 * lines + 180 * specs + 10 * complexity

theorem complexity_gate_monotone (l s c l' s' c' limit : Nat)
    (hl : l ≤ l') (hs : s ≤ s') (hc : c ≤ c')
    (blocked : fileCost l s c > limit * 60) : fileCost l' s' c' > limit * 60 := by
  unfold fileCost at *
  omega

/-- `THM041` (`S041`): Pytest command detection attaches JUnit XML conformance evidence
    whenever the runner and command represent pytest, never duplicates an existing
    `--junitxml` option, and rejects unrecognized runners cleanly. -/
def pytestEvidenceAttached (runnerIsPytest hasPytestToken : Bool) : Bool :=
  runnerIsPytest && hasPytestToken

def shouldAppendJunitFlag (runnerIsPytest hasPytestToken hasExistingJunit : Bool) : Bool :=
  pytestEvidenceAttached runnerIsPytest hasPytestToken && !hasExistingJunit

theorem pytest_junit_attachment_sound (runnerIsPytest hasPytestToken hasExistingJunit : Bool) :
    (runnerIsPytest = true → hasPytestToken = true →
      pytestEvidenceAttached runnerIsPytest hasPytestToken = true) ∧
    (hasExistingJunit = true →
      shouldAppendJunitFlag runnerIsPytest hasPytestToken hasExistingJunit = false) ∧
    ((runnerIsPytest = false ∨ hasPytestToken = false) →
      pytestEvidenceAttached runnerIsPytest hasPytestToken = false) := by
  cases runnerIsPytest <;> cases hasPytestToken <;> cases hasExistingJunit <;>
    simp [pytestEvidenceAttached, shouldAppendJunitFlag]

end GroundControl.Verification
