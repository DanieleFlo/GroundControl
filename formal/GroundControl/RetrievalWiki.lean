import GroundControl.Core

/-!
# GroundControl.RetrievalWiki (`FM005`)

Formal models and proofs for GroundControl's retrieval engine and documentation wiki:
- **Hybrid FTS5 + Embedding RRF Search (`THM009` -> `S009`)**:
  Models Reciprocal Rank Fusion denominators, integer-scaled RRF score ordering, and
  automatic graceful degradation to lexical FTS5 when semantic embeddings are unavailable.
- **Local embeddings (`THM095` -> `S073`)**:
  Proves that only a project that chose Gemini sends texts outside, that the model is loaded only
  from complete weights, and that a second start and an interruption lose no work.
- **Groups of texts (`THM118` -> `S083`)**:
  Proves that texts computed in groups are neither lost, repeated nor reordered, and that only a
  text alone can exceed the limit of a group.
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
- Formalizes: `S009`, `S011`, `S073`, `S080`, `S083`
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
    degrade cleanly to `.lexicalFallback` when embeddings are unavailable.

[S009 REQ-02] «using Reciprocal Rank Fusion»
[S009 REQ-03] «SHALL degrade cleanly to lexical FTS5 fallback»

Not modelled: the exact score. The model scales the reciprocal rank to whole numbers. -/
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

/-! ## 1b. Local Embeddings (`S073`) -/

inductive Provider where
  | onComputer
  | gemini
  deriving DecidableEq, Repr

/-- The provider that reads a text: the chosen one, or none while it is not available. -/
def textReader (chosen : Provider) (localReady hasKey : Bool) : Option Provider :=
  match chosen with
  | .onComputer => if localReady then some .onComputer else none
  | .gemini => if hasKey then some .gemini else none

/-- The downloaded parts, the only running process, and whether it has loaded the model. -/
structure LocalModel where
  parts : Nat
  running : Option Nat
  loaded : Bool
  deriving DecidableEq, Repr

inductive ModelEvent where
  | start (process : Nat)
  | downloadPart
  | load
  | stop
  deriving DecidableEq, Repr

def modelStep (total : Nat) (m : LocalModel) : ModelEvent → LocalModel
  | .start process => if m.running.isNone then { m with running := some process } else m
  | .downloadPart => if m.running.isSome ∧ m.parts < total then { m with parts := m.parts + 1 } else m
  | .load => if m.running.isSome ∧ m.parts = total then { m with loaded := true } else m
  | .stop => { m with running := none, loaded := false }

theorem modelStep_safe (total : Nat) (m : LocalModel) (e : ModelEvent)
    (h : m.loaded = true → m.parts = total) :
    ((modelStep total m e).loaded = true → (modelStep total m e).parts = total) ∧
    m.parts ≤ (modelStep total m e).parts := by
  cases e <;> simp only [modelStep]
  · split <;> exact ⟨h, Nat.le_refl _⟩
  · split
    · rename_i more
      exact ⟨fun loaded => absurd (h loaded) (by omega), Nat.le_succ _⟩
    · exact ⟨h, Nat.le_refl _⟩
  · split
    · rename_i complete
      exact ⟨fun _ => complete.2, Nat.le_refl _⟩
    · exact ⟨h, Nat.le_refl _⟩
  · exact ⟨fun loaded => by simp at loaded, Nat.le_refl _⟩

/-- `THM095` (`S073`):
    1. Gemini reads a text only if the project chose it, also when a key is present;
    2. After any events the model is loaded only from complete weights;
    3. No event, such as an interruption, loses downloaded parts;
    4. A start changes nothing while another process runs.

[S009 REQ-04] «MUST NOT send text to Google Gemini unless the project chooses that provider»
[S073 REQ-04] «incomplete weights MUST NOT be loaded» -/
theorem local_embeddings_private_and_complete (total : Nat) (events : List ModelEvent)
    (m : LocalModel) (h : m.loaded = true → m.parts = total) :
    (∀ chosen localReady hasKey,
      textReader chosen localReady hasKey = some .gemini → chosen = .gemini) ∧
    ((events.foldl (modelStep total) m).loaded = true →
      (events.foldl (modelStep total) m).parts = total) ∧
    m.parts ≤ (events.foldl (modelStep total) m).parts ∧
    (∀ first second, m.running = some first → modelStep total m (.start second) = m) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro chosen localReady hasKey
    cases chosen <;> cases localReady <;> cases hasKey <;> simp [textReader]
  · induction events generalizing m with
    | nil => exact h
    | cons e rest ih => exact ih _ (modelStep_safe total m e h).1
  · induction events generalizing m with
    | nil => exact Nat.le_refl _
    | cons e rest ih =>
      have step := modelStep_safe total m e h
      exact Nat.le_trans step.2 (ih _ step.1)
  · intro first second running
    simp [modelStep, running]

/-- A project that may ask the process of the local model for its vectors (`S080`). -/
structure IndexRequest where
  project : String
  byMeaning : Bool
  folderExists : Bool
  deriving DecidableEq, Repr

/-- The projects that the process really indexes. -/
def indexedProjects (requests : List IndexRequest) : List IndexRequest :=
  requests.filter fun r => r.byMeaning && r.folderExists

/-- `THM115` (`S080`):
    1. A project that searches by words only, such as those of the browser checks, or whose folder
       is gone, is never indexed;
    2. Every other project still is;
    3. If all requests come from such projects, the process has nothing to do.

[S080 R01] «SHALL use the search by words only» «SHALL skip a project whose folder no longer
exists»

Kept separate: the model of S073 describes how the weights are downloaded and loaded, this one which
projects the process works for. -/
theorem removed_and_words_only_projects_cost_nothing (requests : List IndexRequest) :
    (∀ r ∈ indexedProjects requests, r.byMeaning = true ∧ r.folderExists = true) ∧
    (∀ r ∈ requests, r.byMeaning = true → r.folderExists = true → r ∈ indexedProjects requests) ∧
    ((∀ r ∈ requests, r.byMeaning = false ∨ r.folderExists = false) →
      indexedProjects requests = []) := by
  refine ⟨?_, ?_, ?_⟩
  · intro r member
    simpa using (List.mem_filter.mp member).2
  · intro r member meaning folder
    exact List.mem_filter.mpr ⟨member, by simp [meaning, folder]⟩
  · intro none
    refine List.filter_eq_nil_iff.mpr fun r member => ?_
    cases none r member with
    | inl h => simp [h]
    | inr h => simp [h]

/-- Adds texts to the open group while they fit, and opens another one when they do not. -/
def fillGroup {Text : Type} (tokens : Text → Nat) (limit most : Nat) (opened : List Text) :
    List Text → List (List Text)
  | [] => [opened]
  | text :: rest =>
    if (opened.map tokens).sum + tokens text ≤ limit ∧ opened.length < most then
      fillGroup tokens limit most (opened ++ [text]) rest
    else opened :: fillGroup tokens limit most [text] rest

/-- The groups of texts that are computed together. -/
def textGroups {Text : Type} (tokens : Text → Nat) (limit most : Nat) : List Text → List (List Text)
  | [] => []
  | text :: rest => fillGroup tokens limit most [text] rest

/-- `THM118` (`S083`):
    1. The groups, one after the other, are the texts in their order: none is lost or repeated;
    2. A group holds a single text, or its tokens and its texts are within the limits.

[S083 R04] «Every text SHALL give one vector, in the order of the texts, and a group SHALL exceed 512
tokens only when it holds a single text»

Not modelled: the numbers of the vectors, which the tests compare with PyTorch.

Kept separate: the model of S073 describes the download and the process, this one the order of the work. -/
theorem text_groups_keep_every_text {Text : Type} (tokens : Text → Nat) (limit most : Nat)
    (texts : List Text) :
    (textGroups tokens limit most texts).flatten = texts ∧
    ∀ group ∈ textGroups tokens limit most texts,
      group.length = 1 ∨ ((group.map tokens).sum ≤ limit ∧ group.length ≤ most) := by
  have filled : ∀ (rest opened : List Text),
      (opened.length = 1 ∨ ((opened.map tokens).sum ≤ limit ∧ opened.length ≤ most)) →
      (fillGroup tokens limit most opened rest).flatten = opened ++ rest ∧
      ∀ group ∈ fillGroup tokens limit most opened rest,
        group.length = 1 ∨ ((group.map tokens).sum ≤ limit ∧ group.length ≤ most) := by
    intro rest
    induction rest with
    | nil => intro opened fits; simpa [fillGroup] using fits
    | cons text rest ih =>
      intro opened fits
      simp only [fillGroup]
      split
      · rename_i room
        have next := ih (opened ++ [text]) (Or.inr (by
          simp only [List.map_append, List.sum_append, List.length_append]
          simp
          omega))
        exact ⟨by simpa using next.1, next.2⟩
      · have next := ih [text] (Or.inl rfl)
        refine ⟨by simp [next.1], fun group member => ?_⟩
        cases List.mem_cons.mp member with
        | inl same => exact same ▸ fits
        | inr later => exact next.2 group later
  cases texts with
  | nil => simp [textGroups]
  | cons text rest => exact filled rest [text] (Or.inl rfl)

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
       monotonic token bounds (`summary ≤ outline ≤ full ≤ maxTokens`).

[S011 REQ-01] «MUST remain immutable across all `spec wiki compile` runs»
[S011 REQ-03] «3-level progressive disclosure (`summary`, `outline`, `full`)» -/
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
       list of a page can be written with the final line numbers.

[S011 REQ-05] «SHALL compute line ranges only from the final text of each file»
[S011 REQ-06] «long pages SHALL start with their own chapter list» -/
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

/-- [S040 R01] «preserve previously valid documents on write failures» -/
theorem failed_publication_keeps_wiki (previous staged : List String) :
    publishPages previous staged false = previous := by rfl

/-- `THM042` (`S042`): Default `AGENTS.md` compilation obeys `manage_agents_md`
    and explicit `--no-agents-md` always preserves the existing file. -/
def effectiveWriteAgentsMd (manageAgentsMd : Bool) (overrideFlag : Option Bool) : Bool :=
  overrideFlag.getD manageAgentsMd

/-- [S042 R03] «SHALL preserve existing AGENTS.md untouched unless explicitly overridden» -/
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

/-- [S046 R01] «so a successful retry does not obscure intermittent failures» -/
theorem successful_retry_preserves_compile_failure
    (history : List WikiCompileFailure) (entry : WikiCompileFailure) :
    recordCompileAttempt (recordCompileAttempt history (some entry)) none = history ++ [entry] ∧
    entry ∈ recordCompileAttempt (recordCompileAttempt history (some entry)) none := by
  simp [recordCompileAttempt]

end GroundControl.RetrievalWiki
