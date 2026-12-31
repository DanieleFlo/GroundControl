import GroundControl.Core

/-!
# GroundControl.Graph (`FM002`)

Formal models and proofs for the GroundControl specification graph:
- **Conservative Policy Inheritance & Acyclic Hierarchy (`THM003` -> `S003`)**:
  Multi-ancestor join monotonicity, strict partial-order properties (`irreflexive` + `asymmetric`).
- **Static Python AST Symbol Binding (`THM004` -> `S004`)**:
  Exact 4-way classification (`.error`, `.missing`, `.resolved`, `.ambiguous`).
- **Separate Formal Guarantee Matrix (`THM014` -> `S014`)**:
  Logical independence between Lean model proofs and Python implementation conformance.
- **Arbitrary-Depth Trunk-Branch-Leaf & Dual Lean Grounding (`THM023` -> `S023`)**:
  Inductive multi-hop reachability proving that grounding propagates along arbitrarily deep
  specification hierarchies AND dual Lean 4 dependency chains.

## Module Connections
- Imports: `GroundControl.Core` (`FM001`)
- Formalizes: `S003`, `S004`, `S014`, `S023`, `S069`, `S076`
- Conformance tests: `tests/test_lean_conformance.py` (`T001`)
-/

namespace GroundControl.Graph

open GroundControl

/-! ## 1. Conservative Policy Inheritance & Acyclic Hierarchy (`S003`) -/

/-- Resolve effective policy conservatively across an arbitrary ancestor chain. -/
def resolveEffectivePolicy (declared : PolicyMode) (ancestors : List PolicyMode) : PolicyMode :=
  ancestors.foldl maxPolicy declared

/-- Accumulator monotonicity: folding `maxPolicy` over any ancestor list never lowers rank. -/
theorem foldl_maxPolicy_ge_acc (acc : PolicyMode) (ps : List PolicyMode) :
    policyRank (ps.foldl maxPolicy acc) >= policyRank acc := by
  induction ps generalizing acc with
  | nil => exact Nat.le_refl _
  | cons hd tl ih =>
    simp only [List.foldl_cons]
    have h1 := maxPolicy_rank_ge_left acc hd
    have h2 := ih (maxPolicy acc hd)
    omega

/-- Membership dominance: every ancestor in the chain bounds the resolved policy from below. -/
theorem foldl_maxPolicy_ge_mem (acc : PolicyMode) (ps : List PolicyMode) (p : PolicyMode)
    (hmem : p ∈ ps) :
    policyRank (ps.foldl maxPolicy acc) >= policyRank p := by
  induction ps generalizing acc with
  | nil => cases hmem
  | cons hd tl ih =>
    simp only [List.foldl_cons]
    cases hmem with
    | head =>
      have h1 := maxPolicy_rank_ge_right acc p
      have h2 := foldl_maxPolicy_ge_acc (maxPolicy acc p) tl
      omega
    | tail _ htl =>
      exact ih (maxPolicy acc hd) htl

/-- Tight upper bound: if `bound` dominates both `acc` and every ancestor, it dominates the fold. -/
theorem foldl_maxPolicy_le_bound (acc : PolicyMode) (ps : List PolicyMode) (bound : Nat)
    (hacc : policyRank acc ≤ bound)
    (hall : ∀ p ∈ ps, policyRank p ≤ bound) :
    policyRank (ps.foldl maxPolicy acc) ≤ bound := by
  induction ps generalizing acc with
  | nil => exact hacc
  | cons hd tl ih =>
    simp only [List.foldl_cons]
    apply ih
    · rw [maxPolicy_rank_eq_max]
      have hhd : policyRank hd ≤ bound := hall hd (List.Mem.head tl)
      omega
    · intro p hp
      exact hall p (List.Mem.tail hd hp)

/-- Extending an ancestor chain with extra ancestors can only maintain or tighten effective policy. -/
theorem resolveEffectivePolicy_append_monotone
    (declared : PolicyMode) (anc1 anc2 : List PolicyMode) :
    policyRank (resolveEffectivePolicy declared (anc1 ++ anc2)) >=
      policyRank (resolveEffectivePolicy declared anc1) := by
  unfold resolveEffectivePolicy
  rw [List.foldl_append]
  exact foldl_maxPolicy_ge_acc _ anc2

/-- `THM003` (`S003`): Conservative policy inheritance never weakens the declared policy or
    any ancestor policy, never invents protection stronger than the chain maximum, and is
    monotone when additional ancestors are appended.

[S003 REQ-02] «MUST conservatively preserve the strictest policy along all ancestors»

Not modelled: the batching and the browser heartbeat of S033. Only the policy that S033 resolves
in one batch is modeled. -/
theorem policy_inheritance_never_weakens
    (declared : PolicyMode) (ancestors : List PolicyMode) :
    policyRank (resolveEffectivePolicy declared ancestors) >= policyRank declared ∧
    (∀ anc ∈ ancestors, policyRank (resolveEffectivePolicy declared ancestors) >= policyRank anc) ∧
    (∀ bound : Nat, policyRank declared ≤ bound →
      (∀ anc ∈ ancestors, policyRank anc ≤ bound) →
      policyRank (resolveEffectivePolicy declared ancestors) ≤ bound) := by
  refine ⟨foldl_maxPolicy_ge_acc declared ancestors, ?_, ?_⟩
  · intro anc hanc
    exact foldl_maxPolicy_ge_mem declared ancestors anc hanc
  · intro bound hdecl hall
    exact foldl_maxPolicy_le_bound declared ancestors bound hdecl hall

/-- Removing an edge takes `lost` out of the ancestors of a node and leaves `kept`. The removal
    relaxes the node when its effective policy loses rank (`S069`). -/
def removalRelaxes (declared : PolicyMode) (kept lost : List PolicyMode) : Bool :=
  decide (policyRank (resolveEffectivePolicy declared kept) <
    policyRank (resolveEffectivePolicy declared (kept ++ lost)))

/-- An edge is removed at once unless that relaxes a policy and nobody has approved it. -/
def edgeRemoved (declared : PolicyMode) (kept lost : List PolicyMode) (approved : Bool) : Bool :=
  !removalRelaxes declared kept lost || approved

/-- `THM088` (`S069`): without approval an edge is removed exactly when the protection of the
    node stays the same, and an approved removal always applies.

[S069 R01] «IF removing an edge would relax the effective policy of any node, THEN the system
SHALL keep the edge»
[S069 R03] «WHEN removing an edge relaxes no effective policy, the system SHALL remove it at once» -/
theorem edge_removal_keeps_protection (declared : PolicyMode) (kept lost : List PolicyMode) :
    (edgeRemoved declared kept lost false = true ↔
      policyRank (resolveEffectivePolicy declared kept) =
        policyRank (resolveEffectivePolicy declared (kept ++ lost))) ∧
    edgeRemoved declared kept lost true = true := by
  have h := resolveEffectivePolicy_append_monotone declared kept lost
  constructor
  · simp only [edgeRemoved, removalRelaxes, Bool.or_false, Bool.not_eq_true',
      decide_eq_false_iff_not]
    omega
  · simp [edgeRemoved]

/-- Transitive closure of a directed graph edge relation `r`. -/
inductive TransReach {α : Type} (r : α → α → Prop) : α → α → Prop where
  | single {a b : α} : r a b → TransReach r a b
  | step {a b c : α} : r a b → TransReach r b c → TransReach r a c

/-- Transitivity of `TransReach` (path concatenation). -/
theorem TransReach.trans {α : Type} {r : α → α → Prop} {a b c : α}
    (hab : TransReach r a b) (hbc : TransReach r b c) :
    TransReach r a c := by
  induction hab with
  | single h => exact TransReach.step h hbc
  | step h _ ih => exact TransReach.step h (ih hbc)

/-- An acyclic `parent_of` hierarchy is irreflexive (no direct self-parenting). -/
theorem acyclic_parent_irreflexive {α : Type} (parentOf : α → α → Prop)
    (hAcyclic : ∀ x, ¬ TransReach parentOf x x) (x : α) :
    ¬ parentOf x x := by
  intro hSelf
  exact hAcyclic x (TransReach.single hSelf)

/-- An acyclic `parent_of` hierarchy is asymmetric (no mutual parent cycles of any length). -/
theorem acyclic_parent_asymmetric {α : Type} (parentOf : α → α → Prop)
    (hAcyclic : ∀ x, ¬ TransReach parentOf x x) {x y : α}
    (hxy : TransReach parentOf x y) :
    ¬ TransReach parentOf y x := by
  intro hyx
  exact hAcyclic x (TransReach.trans hxy hyx)

/-! ## 2. Static Python AST Symbol Binding (`S004`) -/

/-- Deterministic static AST symbol resolution given root-path containment and AST match count. -/
def resolveStaticBinding (withinRoot : Bool) (matchCount : Nat) : BindingStatus :=
  if !withinRoot then .error
  else if matchCount = 0 then .missing
  else if matchCount = 1 then .resolved
  else .ambiguous

/-- `THM004` (`S004`): Complete 4-way characterization of static AST binding resolution:
    - `.resolved` iff the file stays inside project root AND matches a unique symbol (`matchCount = 1`);
    - `.error` iff the path escapes the project root;
    - `.missing` iff inside root with zero matching symbols;
    - `.ambiguous` iff inside root with `matchCount >= 2` (forbidding silent rebinding).

[S004 REQ-02] «SHALL report `missing` or `ambiguous` explicitly and MUST NOT silently rebind»
[S004 REQ-03] «MUST reject any path resolving outside `project_root`» -/
theorem binding_resolution_requires_unique_symbol_and_root
    (withinRoot : Bool) (matchCount : Nat) :
    (resolveStaticBinding withinRoot matchCount = .resolved ↔
      withinRoot = true ∧ matchCount = 1) ∧
    (resolveStaticBinding withinRoot matchCount = .error ↔
      withinRoot = false) ∧
    (resolveStaticBinding withinRoot matchCount = .missing ↔
      withinRoot = true ∧ matchCount = 0) ∧
    (resolveStaticBinding withinRoot matchCount = .ambiguous ↔
      withinRoot = true ∧ matchCount >= 2) := by
  unfold resolveStaticBinding
  cases withinRoot with
  | false => simp
  | true =>
    by_cases h0 : matchCount = 0
    · subst h0; simp
    · by_cases h1 : matchCount = 1
      · subst h1; simp
      · have hge2 : matchCount >= 2 := by omega
        simp [h0, h1, hge2]

/-! ## 3. Separate Formal Guarantee Matrix (`S014`) -/

/-- Two-axis guarantee record keeping Lean model proofs strictly separated from code conformance. -/
structure GuaranteeMatrix where
  modelProofPassed : Bool
  codeConformancePassed : Bool
  deriving DecidableEq, Repr

/-- Combined end-to-end guarantee requires BOTH independent axes to pass. -/
def GuaranteeMatrix.endToEndVerified (g : GuaranteeMatrix) : Bool :=
  g.modelProofPassed && g.codeConformancePassed

/-- `THM014` (`S014`): Model proofs and Python code conformance are logically independent:
    every `(model, conformance)` boolean combination is realizable, a passing model proof
    alone never implies passing conformance, and end-to-end verification requires both.

[S014 REQ-01] «SHALL track Lean model proofs […] independently from Python implementation
conformance» -/
theorem model_proof_and_conformance_independent :
    (∀ m c : Bool, ∃ g : GuaranteeMatrix,
      g.modelProofPassed = m ∧ g.codeConformancePassed = c) ∧
    (∀ g : GuaranteeMatrix,
      g.endToEndVerified = true ↔
        g.modelProofPassed = true ∧ g.codeConformancePassed = true) := by
  constructor
  · intro m c
    exact ⟨{ modelProofPassed := m, codeConformancePassed := c }, rfl, rfl⟩
  · intro g
    unfold GuaranteeMatrix.endToEndVerified
    simp [Bool.and_eq_true]

/-! ## 4. Arbitrary-Depth Trunk-Branch-Leaf & Dual Lean Grounding (`S023`) -/

/-- Inductive Trunk-Branch-Leaf grounding reachability for active specifications (`S023`).
    A spec is grounded if it has a direct code binding (`leaf`) or connects to a grounded spec (`branch`). -/
inductive SpecGrounded {Id : Type}
    (hasBinding : Id → Prop)
    (groundingStep : Id → Id → Prop) : Id → Prop where
  | leaf {s : Id} : hasBinding s → SpecGrounded hasBinding groundingStep s
  | branch {s t : Id} : groundingStep s t → SpecGrounded hasBinding groundingStep t →
      SpecGrounded hasBinding groundingStep s

/-- Multi-hop grounding lift: any specification reaching a grounded spec in `k >= 1` hops is grounded. -/
theorem SpecGrounded.of_transReach {Id : Type}
    {hasBinding : Id → Prop} {groundingStep : Id → Id → Prop} {s t : Id}
    (hpath : TransReach groundingStep s t)
    (ht : SpecGrounded hasBinding groundingStep t) :
    SpecGrounded hasBinding groundingStep s := by
  induction hpath with
  | single hedge => exact SpecGrounded.branch hedge ht
  | step hedge _ ih => exact SpecGrounded.branch hedge (ih ht)

/-- Inductive Dual Lean 4 formalization grounding reachability (`S014` / `S023`).
    A Lean artifact is grounded if it directly formalizes a grounded spec (`direct`) or is
    transitively used by a formally grounded Lean artifact (`supporting`). -/
inductive FormalGrounded {FId SId : Type}
    (specGrounded : SId → Prop)
    (formalizes : FId → SId → Prop)
    (usedBy : FId → FId → Prop) : FId → Prop where
  | direct {f : FId} {s : SId} :
      formalizes f s → specGrounded s → FormalGrounded specGrounded formalizes usedBy f
  | supporting {f g : FId} :
      usedBy f g → FormalGrounded specGrounded formalizes usedBy g →
      FormalGrounded specGrounded formalizes usedBy f

/-- Multi-hop formal grounding lift: any foundational Lean module/lemma reaching a grounded
    theorem through `k >= 1` `usedBy` dependencies is formally grounded. -/
theorem FormalGrounded.of_transReach {FId SId : Type}
    {specGrounded : SId → Prop} {formalizes : FId → SId → Prop} {usedBy : FId → FId → Prop}
    {f g : FId}
    (hpath : TransReach usedBy f g)
    (hg : FormalGrounded specGrounded formalizes usedBy g) :
    FormalGrounded specGrounded formalizes usedBy f := by
  induction hpath with
  | single hedge => exact FormalGrounded.supporting hedge hg
  | step hedge _ ih => exact FormalGrounded.supporting hedge (ih hg)

/-- `THM023` (`S023`): General multi-hop Trunk-Branch-Leaf soundness across both trees:
    given ANY code-bound leaf specification `leafSpec`, ANY arbitrary-depth specification path
    `trunk ->+ leafSpec`, a theorem `leafTheorem` formalizing `trunk`, and ANY arbitrary-depth
    Lean usage chain `foundationalModel ->+ leafTheorem`, BOTH `trunk` and `foundationalModel`
    are inductively grounded.

[S023 REQ-01] «MUST transitively reach at least one code-bound leaf specification»
[S023 REQ-02] «be transitively used by a formally grounded Lean artifact» -/
theorem trunk_branch_leaf_grounding_sound {SId FId : Type}
    (hasBinding : SId → Prop) (groundingStep : SId → SId → Prop)
    (formalizes : FId → SId → Prop) (usedBy : FId → FId → Prop)
    (trunk leafSpec : SId) (foundationalModel leafTheorem : FId)
    (hBound : hasBinding leafSpec)
    (hSpecPath : TransReach groundingStep trunk leafSpec)
    (hForm : formalizes leafTheorem trunk)
    (hFormalPath : TransReach usedBy foundationalModel leafTheorem) :
    SpecGrounded hasBinding groundingStep trunk ∧
    FormalGrounded (SpecGrounded hasBinding groundingStep) formalizes usedBy leafTheorem ∧
    FormalGrounded (SpecGrounded hasBinding groundingStep) formalizes usedBy foundationalModel := by
  have hLeaf : SpecGrounded hasBinding groundingStep leafSpec := SpecGrounded.leaf hBound
  have hTrunk : SpecGrounded hasBinding groundingStep trunk :=
    SpecGrounded.of_transReach hSpecPath hLeaf
  have hThm : FormalGrounded (SpecGrounded hasBinding groundingStep) formalizes usedBy leafTheorem :=
    FormalGrounded.direct hForm hTrunk
  have hMod : FormalGrounded (SpecGrounded hasBinding groundingStep) formalizes usedBy foundationalModel :=
    FormalGrounded.of_transReach hFormalPath hThm
  exact ⟨hTrunk, hThm, hMod⟩

/-! ## 5. Transparent Code Exclusions & Protected `.spec/` Boundary (`S026`) -/

/-- Formal evaluation inputs for a single exclusion rule (`EXC-xxx`) on a candidate symbol/file. -/
structure ExclusionEval where
  ruleEnabled : Bool
  targetsSpecMeta : Bool
  patternMatches : Bool
  deriving DecidableEq, Repr

/-- An exclusion rule applies only when enabled, strictly outside `.spec/`, and matched. -/
def exclusionApplies (e : ExclusionEval) : Bool :=
  e.ruleEnabled && !e.targetsSpecMeta && e.patternMatches

/-- Partition discovered symbols (`isExcluded : Bool`) into `(requiredCount, excludedCount)`. -/
def partitionDiscoveredSymbols : List Bool → Nat × Nat
  | []            => (0, 0)
  | true  :: rest => let p := partitionDiscoveredSymbols rest; (p.1, p.2 + 1)
  | false :: rest => let p := partitionDiscoveredSymbols rest; (p.1 + 1, p.2)

/-- Inductive conservation law: `required + excluded == total discovered` for every codebase. -/
theorem partitionDiscoveredSymbols_sum (xs : List Bool) :
    (partitionDiscoveredSymbols xs).1 + (partitionDiscoveredSymbols xs).2 = xs.length := by
  induction xs with
  | nil => rfl
  | cons b tl ih =>
    cases b <;> simp only [partitionDiscoveredSymbols, List.length_cons] <;> omega

/-- `THM026` (`S026`): Code exclusion rules are transparent and bounded:
    1. Disabled rules never exclude any file or symbol;
    2. No exclusion rule can ever exclude authoritative `.spec/` metadata;
    3. Coverage accounting conserves every discovered symbol (`required + excluded = discovered`).

[S026 REQ-02] «never match authoritative `.spec/` metadata, and have zero effect when `enabled =
false`»
[S026 REQ-03] «MUST transparently satisfy the conservation invariant» -/
theorem exclusions_transparent_and_bounded
    (e : ExclusionEval) (discovered : List Bool) :
    (e.ruleEnabled = false → exclusionApplies e = false) ∧
    (e.targetsSpecMeta = true → exclusionApplies e = false) ∧
    (partitionDiscoveredSymbols discovered).1 +
      (partitionDiscoveredSymbols discovered).2 = discovered.length := by
  refine ⟨?_, ?_, partitionDiscoveredSymbols_sum discovered⟩
  · intro hDis
    unfold exclusionApplies
    simp [hDis]
  · intro hSpec
    unfold exclusionApplies
    simp [hSpec]

/-- `THM043` (`S043`): Non-Python bindings invalidate the verified lock whenever their
    normalized fingerprint changes, while Code-to-Spec coverage stays Python-first
    and opt-in for non-Python extensions. -/
def bindingLockValid (savedHash currentHash : Nat) : Bool :=
  savedHash == currentHash

def extensionRequiresCoverage (isPython optedIn : Bool) : Bool :=
  isPython || optedIn

/-- [S043 R02] «invalidate spec.lock when the bound non-Python symbol changes»
[S043 R03] «SHALL remain Python-only by default unless non-Python extensions are explicitly opted
in» -/
theorem multilang_binding_grounding_and_optin_sound
    (savedHash currentHash : Nat) (optedIn : Bool) :
    (savedHash ≠ currentHash → bindingLockValid savedHash currentHash = false) ∧
    extensionRequiresCoverage true optedIn = true ∧
    extensionRequiresCoverage false false = false := by
  refine ⟨?_, ?_, ?_⟩
  · intro hNe
    simp [bindingLockValid, hNe]
  · simp [extensionRequiresCoverage]
  · simp [extensionRequiresCoverage]

/-! ## Behavior Inputs Beyond Code (`S076`) -/

/-- The name of a C function, read from the names before a parenthesis in its header, in order. -/
def callableName (isAttribute : String → Bool) : List String → Option String
  | [] => none
  | name :: rest => if isAttribute name then callableName isAttribute rest else some name

/-- [S082 R01] «skip attributes such as __declspec(...) and __attribute__((...)) before the name of a C function»

Not modelled: how the header is split into names. -/
theorem attributes_never_name_a_function (isAttribute : String → Bool) :
    (∀ (attributes rest : List String) (name : String),
      (∀ a ∈ attributes, isAttribute a = true) → isAttribute name = false →
      callableName isAttribute (attributes ++ name :: rest) = some name) ∧
    (∀ (names : List String) (name : String),
      callableName isAttribute names = some name → isAttribute name = false) := by
  refine ⟨?_, ?_⟩
  · intro attributes rest name skipped real
    induction attributes with
    | nil => simp [callableName, real]
    | cons a more ih =>
      have first : isAttribute a = true := skipped a (by simp)
      simp only [List.cons_append, callableName, first, ite_true]
      exact ih fun b mem => skipped b (by simp [mem])
  · intro names name found
    induction names with
    | nil => simp [callableName] at found
    | cons a more ih =>
      by_cases h : isAttribute a = true
      · simp only [callableName, h, ite_true] at found
        exact ih found
      · simp only [callableName, h] at found
        simp at found
        subst found
        simpa using h

/-- The one answer that each project file gets. -/
inductive FileAnswer where
  | linked
  | notBehavior
  | missing
  | undecided
  deriving DecidableEq, Repr

/-- What is known about a file: a reason to leave it out, a complete link, a known kind of input. -/
structure FileFacts where
  leftOut : Bool
  isLinked : Bool
  knownInput : Bool

/-- A reason to leave a file out comes first, then its link, then the known kinds. -/
def answerFile (f : FileFacts) : FileAnswer :=
  if f.leftOut then .notBehavior
  else if f.isLinked then .linked
  else if f.knownInput then .missing
  else .undecided

def countAnswer (a : FileAnswer) (files : List FileFacts) : Nat :=
  (files.filter (fun f => decide (answerFile f = a))).length

/-- A behavior check passes when it is off, or when no file is missing or undecided. -/
def behaviorCheckPasses (required : Bool) (files : List FileFacts) : Bool :=
  !required || (countAnswer .missing files == 0 && countAnswer .undecided files == 0)

theorem countAnswer_cons (a : FileAnswer) (f : FileFacts) (fs : List FileFacts) :
    countAnswer a (f :: fs) = (if answerFile f = a then 1 else 0) + countAnswer a fs := by
  unfold countAnswer
  by_cases h : answerFile f = a
  · simp [h]; omega
  · simp [h]

theorem answers_sum (files : List FileFacts) :
    countAnswer .linked files + countAnswer .notBehavior files +
      countAnswer .missing files + countAnswer .undecided files = files.length := by
  induction files with
  | nil => rfl
  | cons f fs ih =>
    simp only [countAnswer_cons, List.length_cons]
    cases h : answerFile f <;> simp <;> omega

/-- `THM111` (`S076`): every file has one answer, the four counts add up to the files found,
    a file without a link or a reason never counts as linked, and a project that does not
    ask for the check never fails it.

[S076 REQ-06] «The four counts SHALL add up to the files found, and a missing or undecided file
MUST NOT count as linked»
[S076 REQ-09] «WHILE it is off, the same list SHALL only be reported» -/
theorem behavior_files_fully_accounted (files : List FileFacts) (f : FileFacts) :
    (countAnswer .linked files + countAnswer .notBehavior files +
      countAnswer .missing files + countAnswer .undecided files = files.length) ∧
    (answerFile f = .linked → f.isLinked = true ∧ f.leftOut = false) ∧
    (f.leftOut = false → f.isLinked = false → f.knownInput = false →
      answerFile f = .undecided) ∧
    behaviorCheckPasses false files = true := by
  refine ⟨answers_sum files, ?_, ?_, ?_⟩
  · cases f with
    | mk l i k => cases l <;> cases i <;> cases k <;> simp [answerFile]
  · intro h1 h2 h3
    simp [answerFile, h1, h2, h3]
  · simp [behaviorCheckPasses]

end GroundControl.Graph
