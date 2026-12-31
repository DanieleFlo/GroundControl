import GroundControl.Core

/-!
# GroundControl.Storage (`FM004`)

Formal models and proofs for repository storage, architecture boundaries, and identity invariants:
- **English-Only Repository Policy (`THM001` -> `S001`)**:
  Biconditional over all 5 repository surfaces + single-surface violation refutation.
- **Service Layer & Law of Demeter Boundary (`THM015` -> `S015`)**:
  Universal quantification over presentation adapters proving direct repository bypass is
  forbidden and every 2-hop adapter-to-repository path MUST route through `serviceEngine`.
- **Canonical IR Serialization (`THM017` -> `S017`)**:
  Semantic equivalence biconditional proving canonical projection ignores timestamps while
  injectively preserving `(id, kind, revision, semanticBody)`.
- **Deterministic Snapshot & Namespace Isolation (`THM018` -> `S018`)**:
  List-level snapshot invariance under arbitrary timestamp rewrites + composite PK separation.
- **Multi-Step Monotonic Revisions (`THM019` -> `S019`)**:
  Induction over `n` sequential updates proving exact revision/history growth and purity.
- **Disjoint Task vs. Test Prefixes (`THM024` -> `S024`)**:
  Universal disjointness `"TSK-" ++ toString n ≠ "T" ++ toString m` for ALL `n m : Nat`!

## Module Connections
- Imports: `GroundControl.Core` (`FM001`)
- Formalizes: `S001`, `S015`, `S017`, `S018`, `S019`, `S024`
-/

namespace GroundControl.Storage

/-! ## 1. Strict English-Only Repository Policy (`S001`) -/

inductive Language where
  | english
  | nonEnglish
  deriving DecidableEq, Repr

structure RepoSurfaces where
  sourceCode : Language
  cliOutput : Language
  uiLabels : Language
  tests : Language
  specs : Language
  deriving DecidableEq, Repr

def RepoSurfaces.isEnglishOnly (s : RepoSurfaces) : Bool :=
  s.sourceCode == .english &&
  s.cliOutput == .english &&
  s.uiLabels == .english &&
  s.tests == .english &&
  s.specs == .english

/-- `THM001` (`S001`): English-only compliance holds iff every software and specification
    surface is English; any single non-English surface invalidates compliance.

[S001 REQ-01] «All source code, identifiers, comments, and docstrings SHALL be written strictly in
English»
[S001 REQ-02] «All CLI output, dashboard UI labels, notifications, error messages, tests, and
specifications MUST be written strictly in English» -/
theorem english_only_requires_all_surfaces (s : RepoSurfaces) :
    s.isEnglishOnly = true ↔
      s.sourceCode = .english ∧
      s.cliOutput = .english ∧
      s.uiLabels = .english ∧
      s.tests = .english ∧
      s.specs = .english := by
  unfold RepoSurfaces.isEnglishOnly
  simp [Bool.and_eq_true, and_assoc]

/-! ## 2. Service Layer Encapsulation & Law of Demeter (`S015`) -/

inductive Layer where
  | cliAdapter
  | dashboardAdapter
  | serviceEngine
  | repository
  deriving DecidableEq, Repr

/-- Presentation adapters that expose GroundControl to agents (CLI) or humans (NiceGUI). -/
def isPresentationAdapter : Layer → Bool
  | .cliAdapter       => true
  | .dashboardAdapter => true
  | _                 => false

/-- Permitted architectural dependency edges (`allowedCall caller callee`). -/
def allowedCall : Layer → Layer → Bool
  | .cliAdapter,       .serviceEngine => true
  | .dashboardAdapter, .serviceEngine => true
  | .serviceEngine,    .repository    => true
  | _,                 _              => false

/-- `THM015` (`S015`): Strict architectural encapsulation:
    1. No presentation adapter may ever call `repository` directly;
    2. The ONLY legal direct callee of any presentation adapter is `serviceEngine`;
    3. Every legal 2-hop path from any presentation adapter to `repository` MUST pass
       through `serviceEngine`.

[S015 REQ-02] «MUST NOT access `engine.repo.*` directly (Law of Demeter)» -/
theorem adapters_mutate_only_via_service_layer :
    (∀ a : Layer, isPresentationAdapter a = true → allowedCall a .repository = false) ∧
    (∀ a tgt : Layer, isPresentationAdapter a = true →
      (allowedCall a tgt = true ↔ tgt = .serviceEngine)) ∧
    (∀ a mid : Layer, isPresentationAdapter a = true →
      allowedCall a mid = true → allowedCall mid .repository = true →
      mid = .serviceEngine) := by
  refine ⟨?_, ?_, ?_⟩
  · intro a ha; cases a <;> simp_all [isPresentationAdapter, allowedCall]
  · intro a tgt ha; cases a <;> cases tgt <;> simp_all [isPresentationAdapter, allowedCall]
  · intro a mid ha h1 h2; cases a <;> cases mid <;> simp_all [isPresentationAdapter, allowedCall]

/-! ## 3. Canonical IR Serialization & Deterministic Snapshots (`S017`, `S018`) -/

structure CanonicalRecord where
  id : String
  kind : String
  revision : Nat
  semanticBody : String
  createdAt : String
  updatedAt : String
  deriving DecidableEq, Repr

/-- Two IR records carry identical semantic content regardless of volatile audit timestamps. -/
def CanonicalRecord.sameSemanticContent (a b : CanonicalRecord) : Prop :=
  a.id = b.id ∧ a.kind = b.kind ∧ a.revision = b.revision ∧ a.semanticBody = b.semanticBody

/-- Canonical structured projection stripping volatile timestamps before deterministic hashing. -/
def canonicalTuple (r : CanonicalRecord) : String × String × Nat × String :=
  (r.id, r.kind, r.revision, r.semanticBody)

/-- `THM017` (`S017`): Canonical IR projection is both deterministic AND semantically lossless:
    two records produce equal canonical projections if and only if they have identical
    `(id, kind, revision, semanticBody)` regardless of timestamps.

[S017 REQ-02] «MUST produce identical output for semantically equal payloads regardless of key
insertion order or volatile audit timestamps» -/
theorem canonical_serialization_deterministic (a b : CanonicalRecord) :
    canonicalTuple a = canonicalTuple b ↔ a.sameSemanticContent b := by
  unfold canonicalTuple CanonicalRecord.sameSemanticContent
  simp [Prod.mk.injEq]

/-- Rewrite volatile audit timestamps on an entire IR record list without changing semantics. -/
def rewriteTimestamps (newCreated newUpdated : String) (records : List CanonicalRecord) :
    List CanonicalRecord :=
  records.map fun r => { r with createdAt := newCreated, updatedAt := newUpdated }

/-- Snapshot digest input over an ordered repository of IR records. -/
def repositorySnapshotInput (records : List CanonicalRecord) :
    List (String × String × Nat × String) :=
  records.map canonicalTuple

/-- Composite SQLite primary key separating entity namespaces (e.g. `node` T001 vs `task` T001). -/
structure CompositeEntityKey where
  entityType : String
  id : String
  deriving DecidableEq, Repr

/-- `THM018` (`S018`): Rewriting `created_at`/`updated_at` timestamps across an arbitrary-size
    repository NEVER alters the canonical snapshot input, and composite primary keys prevent
    cross-namespace ID collisions for every possible identifier `id`.

[S018 REQ-01] «exclude volatile timestamps from `compute_snapshot()`»
[S018 REQ-02] «so nodes, tasks, instructions, workflows, and wiki documents never collide» -/
theorem snapshot_ignores_transient_timestamps
    (records : List CanonicalRecord) (ts1 ts2 id : String) :
    repositorySnapshotInput (rewriteTimestamps ts1 ts2 records) =
      repositorySnapshotInput records ∧
    (CompositeEntityKey.mk "node" id ≠ CompositeEntityKey.mk "task" id) := by
  constructor
  · induction records with
    | nil => rfl
    | cons hd tl ih =>
      simp only [repositorySnapshotInput, rewriteTimestamps, List.map_cons, canonicalTuple] at ih ⊢
      exact congrArg (List.cons (hd.id, hd.kind, hd.revision, hd.semanticBody)) ih
  · simp

/-! ## 4. Multi-Step Monotonic Revision History (`S019`) -/

structure SpecRevisionState where
  revision : Nat
  historyLen : Nat
  deriving DecidableEq, Repr

/-- Apply a single specification update: increment revision and archive the prior snapshot. -/
def applySpecUpdate (s : SpecRevisionState) : SpecRevisionState :=
  { revision := s.revision + 1, historyLen := s.historyLen + 1 }

/-- Apply `n` sequential specification updates. -/
def applySpecUpdates : Nat → SpecRevisionState → SpecRevisionState
  | 0,     s => s
  | n + 1, s => applySpecUpdates n (applySpecUpdate s)

/-- Exact closed form after `n` sequential updates (proved by induction on `n`). -/
theorem applySpecUpdates_exact (n : Nat) (s : SpecRevisionState) :
    (applySpecUpdates n s).revision = s.revision + n ∧
    (applySpecUpdates n s).historyLen = s.historyLen + n := by
  induction n generalizing s with
  | zero => simp [applySpecUpdates]
  | succ k ih =>
    simp only [applySpecUpdates, applySpecUpdate]
    have ⟨hr, hh⟩ := ih { revision := s.revision + 1, historyLen := s.historyLen + 1 }
    dsimp only at hr hh
    exact ⟨by omega, by omega⟩

/-- `THM019` (`S019`): Any non-empty sequence of `n > 0` specification mutations strictly
    increments `revision` by `n`, appends `n` immutable history entries, and preserves
    deterministic rendering across any two states with identical canonical projections.

[S019 REQ-01] «SHALL increment `revision` by 1 and append the prior snapshot to immutable
`history`»
[S019 REQ-03] «MUST render deterministic Markdown, safe HTML, Mermaid, and Graphviz DOT views
purely from authoritative IR state» -/
theorem renderer_deterministic_and_history_monotonic
    (n : Nat) (hn : n > 0) (s : SpecRevisionState)
    (a b : CanonicalRecord) (hsame : a.sameSemanticContent b)
    (render : (String × String × Nat × String) → String) :
    (applySpecUpdates n s).revision > s.revision ∧
    (applySpecUpdates n s).historyLen = s.historyLen + n ∧
    render (canonicalTuple a) = render (canonicalTuple b) := by
  have ⟨hr, hh⟩ := applySpecUpdates_exact n s
  have hcanon : canonicalTuple a = canonicalTuple b :=
    (canonical_serialization_deterministic a b).mpr hsame
  exact ⟨by omega, hh, congrArg render hcanon⟩

/-! ## 5. Universal Prefix Disjointness: `TSK-` vs. `T` (`S024`) -/

/-- Predicate characterizing ASCII decimal digits `'0'` through `'9'`. -/
def isDecimalDigit (c : Char) : Bool :=
  '0' ≤ c && c ≤ '9'

/-- `Nat.digitChar d` always produces an ASCII decimal digit for every base-10 remainder `d < 10`. -/
theorem digitChar_isDecimalDigit (d : Nat) (hd : d < 10) :
    isDecimalDigit (Nat.digitChar d) = true := by
  have : d = 0 ∨ d = 1 ∨ d = 2 ∨ d = 3 ∨ d = 4 ∨
         d = 5 ∨ d = 6 ∨ d = 7 ∨ d = 8 ∨ d = 9 := by omega
  rcases this with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> decide

/-- Induction over `Nat.toDigitsCore`: every emitted base-10 character is a decimal digit. -/
theorem toDigitsCore_all_decimal (fuel n : Nat) (acc : List Char)
    (hacc : ∀ c ∈ acc, isDecimalDigit c = true) :
    ∀ c ∈ Nat.toDigitsCore 10 fuel n acc, isDecimalDigit c = true := by
  induction fuel generalizing n acc with
  | zero =>
    simpa [Nat.toDigitsCore] using hacc
  | succ f ih =>
    unfold Nat.toDigitsCore
    dsimp only
    have hdig : isDecimalDigit (Nat.digitChar (n % 10)) = true :=
      digitChar_isDecimalDigit (n % 10) (Nat.mod_lt n (by decide))
    have hcons : ∀ c ∈ Nat.digitChar (n % 10) :: acc, isDecimalDigit c = true := by
      intro c hc
      cases hc with
      | head => exact hdig
      | tail _ htl => exact hacc c htl
    split
    · exact hcons
    · exact ih (n / 10) (Nat.digitChar (n % 10) :: acc) hcons

/-- Every character in `Nat.repr m` is an ASCII decimal digit (`'0'`–`'9'`), never `'S'`. -/
theorem nat_repr_all_decimal (m : Nat) :
    ∀ c ∈ (Nat.repr m).toList, isDecimalDigit c = true := by
  unfold Nat.repr Nat.toDigits
  simpa using toDigitsCore_all_decimal (m + 1) m [] (by intro c hc; cases hc)

/-- `THM024` (`S024`): For ANY two natural numbers `n` and `m`, workflow task IDs (`TSK-<n>`)
    and test node IDs (`T<m>`) are strictly disjoint (`"TSK-" ++ toString n ≠ "T" ++ toString m`),
    eliminating namespace collisions across the entire identifier space.

[S024 REQ-01] «strictly disjoint from test node IDs» -/
theorem task_prefix_disjoint_from_test_prefix (n m : Nat) :
    ("TSK-" ++ toString n) ≠ ("T" ++ toString m) := by
  intro hEq
  have hChars : ("TSK-" ++ toString n).toList = ("T" ++ toString m).toList :=
    congrArg String.toList hEq
  simp only [String.toList_append] at hChars
  have hTsk : ("TSK-").toList = ['T', 'S', 'K', '-'] := rfl
  have hT : ("T").toList = ['T'] := rfl
  rw [hTsk, hT] at hChars
  simp only [List.cons_append, List.nil_append, List.cons.injEq] at hChars
  have hSmem : 'S' ∈ (toString m).toList := by
    rw [← hChars.2]
    exact List.Mem.head _
  have hDec : isDecimalDigit 'S' = true := nat_repr_all_decimal m 'S' hSmem
  exact absurd hDec (by decide)

/-! ## 6. Standardized SDD Specification Schema Validation (`S027`) -/

/-- Structural checklist evaluated when validating a specification node against SDD schema v1. -/
structure SpecSchemaCheck where
  isDraft : Bool
  hasIntent : Bool
  requirementCount : Nat
  allReqsNormative : Bool
  scenarioCount : Nat
  allScenariosComplete : Bool
  kindFieldsValid : Bool
  deriving DecidableEq, Repr

/-- Active specifications MUST satisfy every SDD schema clause (EARS + RFC 2119 + Given/When/Then
    + kind-specific fields); `draft` nodes may remain incomplete prior to activation. -/
def SpecSchemaCheck.passes (c : SpecSchemaCheck) : Bool :=
  c.isDraft ||
  (c.hasIntent &&
   (c.requirementCount > 0) &&
   c.allReqsNormative &&
   (c.scenarioCount > 0) &&
   c.allScenariosComplete &&
   c.kindFieldsValid)

/-- `THM027` (`S027`): Complete biconditional characterization of SDD specification schema validation:
    1. Every `draft` specification is allowed to be saved incomplete (`isDraft = true -> passes = true`);
    2. An `active` specification passes schema validation if and only if it declares a non-empty
       `intent`, at least one RFC 2119 / EARS requirement, at least one complete Given/When/Then
       scenario, and valid kind-specific contract/invariant/constraint fields.

[S027 REQ-01] «at least one normative requirement containing an RFC 2119 keyword (SHALL, MUST,
SHOULD, or MAY), and at least one Given/When/Then scenario»
[S027 REQ-04] «MAY persist an incomplete payload» -/
theorem spec_schema_enforces_sdd_structure (c : SpecSchemaCheck) :
    (c.isDraft = true → c.passes = true) ∧
    (c.isDraft = false →
      (c.passes = true ↔
        c.hasIntent = true ∧
        c.requirementCount > 0 ∧
        c.allReqsNormative = true ∧
        c.scenarioCount > 0 ∧
        c.allScenariosComplete = true ∧
        c.kindFieldsValid = true)) := by
  constructor
  · intro hDraft
    unfold SpecSchemaCheck.passes
    simp [hDraft]
  · intro hActive
    unfold SpecSchemaCheck.passes
    simp [hActive, Bool.and_eq_true, decide_eq_true_eq, and_assoc]

/-- Unchanged evidence never triggers a binding write. -/
def needsBindingWrite (before after : String) : Bool := before != after

/-- [S036 R01] «SHALL avoid unchanged binding writes in inspect» -/
theorem unchanged_binding_skips_write (record : String) :
    needsBindingWrite record record = false := by simp [needsBindingWrite]

/-- Normalize CRLF pairs while retaining other bytes. -/
def portableBytes : List Nat -> List Nat
  | 13 :: 10 :: tail => 10 :: portableBytes tail
  | byte :: tail => byte :: portableBytes tail
  | [] => []

/-- [S037 R01] «SHALL normalize line endings for bound text and Lean files when hashing» -/
theorem checkout_newline_invariant (tail : List Nat) :
    portableBytes (13 :: 10 :: tail) = portableBytes (10 :: tail) := by
  simp [portableBytes]

/-- A changed obligation needs both a justification and human consent. -/
def mayReplaceClauses (changed justified approved : Bool) :=
  !changed || (justified && approved)

/-- [S038 R01] «Require an explicit rationale for unmatched clauses»

Not modelled: how a removed clause is recognized. -/
theorem changed_clauses_need_consent (j a : Bool) :
    mayReplaceClauses true j a = true <-> j = true /\ a = true := by
  cases j <;> cases a <;> decide

/-- The state of the optional C library on a computer. -/
inductive NativeLibrary where
  | missing
  | outdated
  | disabled
  | unloadable
  | fits
  deriving DecidableEq

/-- The digest of a folder: the sum of one hash for each file, which wraps around as in C. -/
def folderDigest {File : Type} (hash : File → UInt64) : List File → UInt64
  | [] => 0
  | file :: rest => hash file + folderDigest hash rest

/-- Who answers a read: C only when the library fits, Python otherwise. -/
def answeredBy {Answer : Type} (library : NativeLibrary) (native python : Answer) : Answer :=
  if library = .fits then native else python

/-- [S081 R01] «Every native function that has a Python version SHALL give the same result»
[S081 R04] «IF the library is missing, outdated, disabled […] or cannot be loaded, THEN the system SHALL use the Python version»

Reading adopted: the result of a scan is the set of files that it describes, so the order in which the
operating system lists them must not matter.

Not modelled: that two different folders never have the same digest, which a sum of 64 bits cannot
promise, and that the C code computes this sum, which the comparison tests check. -/
theorem native_scan_ignores_order_and_is_optional {File Answer : Type} (hash : File → UInt64) :
    (∀ {one other : List File}, one.Perm other → folderDigest hash one = folderDigest hash other) ∧
    (∀ (library : NativeLibrary) (native python : Answer),
      (library ≠ .fits → answeredBy library native python = python) ∧
      (native = python → answeredBy library native python = python)) := by
  refine ⟨?_, ?_⟩
  · intro one other same
    induction same with
    | nil => rfl
    | cons file _ ih => simp only [folderDigest, ih]
    | swap a b rest =>
      simp only [folderDigest]
      rw [← UInt64.add_assoc, ← UInt64.add_assoc, UInt64.add_comm (hash b) (hash a)]
    | trans _ _ first second => exact first.trans second
  · intro library native python
    refine ⟨fun unfit => by simp [answeredBy, unfit], fun same => by simp [answeredBy, same]⟩

end GroundControl.Storage
