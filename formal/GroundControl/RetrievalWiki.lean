import GroundControl.Core

/-!
# GroundControl.RetrievalWiki (`FM005`)

Formal models and proofs for GroundControl's retrieval engine and documentation wiki:
- **Hybrid FTS5 + Gemini Embedding 2 RRF Search (`THM009` -> `S009`)**:
  Models Reciprocal Rank Fusion denominators, integer-scaled RRF score ordering, and
  automatic graceful degradation to lexical FTS5 when semantic embeddings are unavailable.
- **Three-Layer Karpathy LLM Wiki & Progressive Disclosure (`THM011` -> `S011`)**:
  Proves by induction over an ARBITRARY sequence of `spec wiki compile` runs that Layer 1
  (`docs/raw/` and `docs/wiki/summaries/`) is strictly immutable, proves the full 6-counter
  `spec wiki lint` soundness biconditional, and proves monotonic progressive disclosure token
  budgets (`summary ≤ outline ≤ full ≤ maxTokens`).
- **Chapter ranges (`THM090` -> `S011`)**:
  Proves that chapters laid out one after the other have valid, ordered and disjoint line
  ranges, and that a chapter list of known length moves all of them by that length.

## Module Connections
- Imports: `GroundControl.Core` (`FM001`)
- Formalizes: `S009`, `S011`
-/

namespace GroundControl.RetrievalWiki

/-! ## 1. Hybrid Reciprocal Rank Fusion & Clean Fallback (`S009`) -/

/-- Reciprocal Rank Fusion denominator (`k + rank + 1`, with standard `k = 60`). -/
def rrfDenom (k rank : Nat) : Nat := k + rank + 1

/-- Integer-scaled RRF contribution (`scale / (k + rank + 1)`). -/
def scaledRrfScore (scale k rank : Nat) : Nat := scale / rrfDenom k rank

inductive RequestedMode where
  | hybrid
  | semantic
  | lexical
  deriving DecidableEq, Repr

inductive EffectiveMode where
  | hybrid
  | semantic
  | lexicalFallback
  | lexical
  deriving DecidableEq, Repr

/-- Resolve requested retrieval mode based on semantic embedding backend availability. -/
def resolveSearchMode (req : RequestedMode) (semanticAvailable : Bool) : EffectiveMode :=
  match req, semanticAvailable with
  | .hybrid,   true  => .hybrid
  | .hybrid,   false => .lexicalFallback
  | .semantic, true  => .semantic
  | .semantic, false => .lexicalFallback
  | .lexical,  _     => .lexical

/-- Higher-ranked results (`r1 < r2`) never receive a lower scaled RRF score than lower-ranked ones. -/
theorem scaledRrfScore_antitone (scale k r1 r2 : Nat) (hlt : r1 < r2) :
    scaledRrfScore scale k r2 ≤ scaledRrfScore scale k r1 := by
  unfold scaledRrfScore rrfDenom
  exact Nat.div_le_div_left (by omega) (by omega)

/-- `THM009` (`S009`): RRF denominators are strictly positive and strictly increasing in rank,
    scaled RRF scores are antitone in rank (better rank => higher or equal score),
    `lexical` mode never requires semantic availability, and both `hybrid` and `semantic`
    degrade cleanly to `.lexicalFallback` when embeddings are unavailable. -/
theorem hybrid_search_falls_back_cleanly (scale k r1 r2 : Nat) (hlt : r1 < r2) :
    rrfDenom k r1 > 0 ∧
    rrfDenom k r1 < rrfDenom k r2 ∧
    scaledRrfScore scale k r2 ≤ scaledRrfScore scale k r1 ∧
    resolveSearchMode .hybrid false = .lexicalFallback ∧
    resolveSearchMode .semantic false = .lexicalFallback ∧
    (∀ avail : Bool, resolveSearchMode .lexical avail = .lexical) := by
  refine ⟨by unfold rrfDenom; omega, by unfold rrfDenom; omega,
    scaledRrfScore_antitone scale k r1 r2 hlt, rfl, rfl, ?_⟩
  intro avail
  cases avail <;> rfl

/-! ## 2. Three-Layer Karpathy LLM Wiki & Progressive Disclosure (`S011`) -/

/-- Three-layer wiki filesystem state (`raw/` immutable, `summaries/` preserved, `wiki/` compiled). -/
structure WikiState where
  rawFiles : List String
  summaryFiles : List String
  compiledPages : List String
  deriving DecidableEq, Repr

/-- Single `spec wiki compile` pass replacing only Layer 2 compiled pages. -/
def compileWiki (w : WikiState) (newCompiled : List String) : WikiState :=
  { w with compiledPages := newCompiled }

/-- Arbitrary sequence of `spec wiki compile` passes. -/
def compileWikiSeq (w : WikiState) : List (List String) → WikiState
  | []             => w
  | pages :: rest  => compileWikiSeq (compileWiki w pages) rest

/-- Induction over arbitrary repeated wiki compilations: Layer 1 (`raw/` & `summaries/`) never changes. -/
theorem compileWikiSeq_preserves_raw_layer (w : WikiState) (batches : List (List String)) :
    (compileWikiSeq w batches).rawFiles = w.rawFiles ∧
    (compileWikiSeq w batches).summaryFiles = w.summaryFiles := by
  induction batches generalizing w with
  | nil => exact ⟨rfl, rfl⟩
  | cons hd tl ih =>
    simp only [compileWikiSeq]
    exact ih (compileWiki w hd)

/-- Six independent health issue counters checked by `spec wiki lint`. -/
structure WikiLintReport where
  brokenLinks : Nat
  unindexedPages : Nat
  missingRawSummaries : Nat
  stalePages : Nat
  wrongRanges : Nat
  contradictions : Nat
  deriving DecidableEq, Repr

def WikiLintReport.issuesCount (r : WikiLintReport) : Nat :=
  r.brokenLinks + r.unindexedPages + r.missingRawSummaries + r.stalePages +
    r.wrongRanges + r.contradictions

def WikiLintReport.isOk (r : WikiLintReport) : Bool :=
  r.issuesCount == 0

/-- Progressive disclosure token budgets (`summary ≤ outline ≤ full ≤ maxTokens`). -/
def progressiveTokenBound (maxTokens summaryLen outlineLen fullLen : Nat) :
    Nat × Nat × Nat :=
  let s := min summaryLen maxTokens
  let o := min (max summaryLen outlineLen) maxTokens
  let f := min (max (max summaryLen outlineLen) fullLen) maxTokens
  (s, o, f)

/-- `THM011` (`S011`):
    1. Any finite sequence of `spec wiki compile` operations leaves `docs/raw/` and
       `docs/wiki/summaries/` strictly unmodified;
    2. `spec wiki lint` passes if and only if all 6 health counters equal zero;
    3. Progressive disclosure (`spec wiki read --level summary|outline|full`) obeys
       monotonic token bounds (`summary ≤ outline ≤ full ≤ maxTokens`). -/
theorem wiki_raw_immutable_and_lint_sound (w : WikiState) (batches : List (List String))
    (r : WikiLintReport) (maxTok sLen oLen fLen : Nat) :
    (compileWikiSeq w batches).rawFiles = w.rawFiles ∧
    (compileWikiSeq w batches).summaryFiles = w.summaryFiles ∧
    (r.isOk = true ↔
      r.brokenLinks = 0 ∧
      r.unindexedPages = 0 ∧
      r.missingRawSummaries = 0 ∧
      r.stalePages = 0 ∧
      r.wrongRanges = 0 ∧
      r.contradictions = 0) ∧
    (let p := progressiveTokenBound maxTok sLen oLen fLen
     p.1 ≤ p.2.1 ∧ p.2.1 ≤ p.2.2 ∧ p.2.2 ≤ maxTok) := by
  have ⟨hRaw, hSum⟩ := compileWikiSeq_preserves_raw_layer w batches
  refine ⟨hRaw, hSum, ?_, ?_⟩
  · unfold WikiLintReport.isOk WikiLintReport.issuesCount
    simp only [beq_iff_eq]
    constructor
    · intro h; omega
    · intro ⟨h1, h2, h3, h4, h5, h6⟩; omega
  · unfold progressiveTokenBound
    dsimp only
    omega

/-- First and last line of each chapter, given the number of lines after each heading. -/
def chapterRanges (start : Nat) : List Nat → List (Nat × Nat)
  | [] => []
  | body :: rest => (start, start + body) :: chapterRanges (start + body + 1) rest

theorem chapterRanges_bounds (start : Nat) (bodies : List Nat) :
    ∀ r ∈ chapterRanges start bodies, start ≤ r.1 ∧ r.1 ≤ r.2 := by
  induction bodies generalizing start with
  | nil => simp [chapterRanges]
  | cons body rest ih =>
    intro r hr
    simp only [chapterRanges, List.mem_cons] at hr
    rcases hr with rfl | hr
    · exact ⟨Nat.le_refl _, Nat.le_add_right _ _⟩
    · have := ih (start + body + 1) r hr
      omega

/-- `THM090` (`S011`):
    1. Every range starts inside the page and ends at or after its heading;
    2. A chapter ends before every following chapter starts;
    3. Inserting `added` lines before the chapters moves every range by `added`, so the chapter
       list of a page can be written with the final line numbers. -/
theorem chapter_ranges_ordered_and_shifted (start added : Nat) (bodies : List Nat) :
    (∀ r ∈ chapterRanges start bodies, start ≤ r.1 ∧ r.1 ≤ r.2) ∧
    (chapterRanges start bodies).Pairwise (fun a b => a.2 < b.1) ∧
    chapterRanges (start + added) bodies =
      (chapterRanges start bodies).map (fun r => (r.1 + added, r.2 + added)) := by
  refine ⟨chapterRanges_bounds start bodies, ?_, ?_⟩
  · induction bodies generalizing start with
    | nil => simp [chapterRanges]
    | cons body rest ih =>
      simp only [chapterRanges, List.pairwise_cons]
      refine ⟨fun b hb => ?_, ih (start + body + 1)⟩
      have := chapterRanges_bounds (start + body + 1) rest b hb
      omega
  · induction bodies generalizing start with
    | nil => rfl
    | cons body rest ih =>
      have h := ih (start + body + 1)
      simp only [chapterRanges, List.map_cons]
      rw [← h]
      congr 2 <;> omega

/-- A failed publication retains the previous collection. -/
def publishPages (previous staged : List String) (success : Bool) :=
  if success then staged else previous

theorem failed_publication_keeps_wiki (previous staged : List String) :
    publishPages previous staged false = previous := by rfl

/-- `THM042` (`S042`): Default `AGENTS.md` compilation obeys `manage_agents_md`
    and explicit `--no-agents-md` always preserves the existing file. -/
def effectiveWriteAgentsMd (manageAgentsMd : Bool) (overrideFlag : Option Bool) : Bool :=
  overrideFlag.getD manageAgentsMd

theorem protected_agents_md_preserved (manageAgentsMd : Bool) :
    effectiveWriteAgentsMd false none = false ∧
    effectiveWriteAgentsMd manageAgentsMd (some false) = false ∧
    effectiveWriteAgentsMd true none = true := by
  simp [effectiveWriteAgentsMd]


/-! ## Persistent compile failure evidence (`S046`) -/

structure WikiCompileFailure where
  snapshot : String
  phase : String
  cause : String
  deriving DecidableEq, Repr

def recordCompileAttempt (history : List WikiCompileFailure)
    (failure : Option WikiCompileFailure) : List WikiCompileFailure :=
  match failure with
  | none => history
  | some entry => history ++ [entry]

theorem successful_retry_preserves_compile_failure
    (history : List WikiCompileFailure) (entry : WikiCompileFailure) :
    recordCompileAttempt (recordCompileAttempt history (some entry)) none = history ++ [entry] ∧
    entry ∈ recordCompileAttempt (recordCompileAttempt history (some entry)) none := by
  simp [recordCompileAttempt]

end GroundControl.RetrievalWiki
