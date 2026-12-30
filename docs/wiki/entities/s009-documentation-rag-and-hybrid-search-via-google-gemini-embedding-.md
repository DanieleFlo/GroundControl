---
id: S009
kind: contract
category: entities
scope: groundcontrol.retrieval
revision: 3
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S009 — Documentation RAG and Hybrid Search via Google Gemini Embedding 2

Provide hybrid lexical (SQLite FTS5) and semantic RAG search over specifications and Markdown documentation using Google Gemini Embedding 2 with clean lexical fallback.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol.retrieval` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L32-37 ~23 tok Inputs — mode: hybrid|semantic|lexical
- L39-41 ~32 tok Outputs — Ranked result list with match_engine, score, snippet, and explicit fallback_reason when…
- L43-45 ~18 tok Preconditions — Rebuildable SQLite caches reside under .spec/cache/.
- L47-50 ~54 tok Postconditions — Hybrid mode fuses FTS5 and semantic rankings via Reciprocal Rank Fusion (RRF, k=60).
- L52-54 ~21 tok Errors — Graceful fallback metadata when GEMINI_API_KEY is unset or provider fails
- L56-68 ~144 tok Requirements — Where GEMINI_API_KEY is configured, RAGService SHALL embed chunks using…
- L70-75 ~72 tok Scenarios — GIVEN GEMINI_API_KEY is not set in the environment
- L77-79 ~25 tok Assumptions — Vector store .spec/cache/vectors.db is rebuildable and excluded from Git snapshots.
- L81-83 ~14 tok Out Of Scope — Hosted remote vector database services.

## Inputs

- query: str
- mode: hybrid|semantic|lexical
- limit: int
- optional GEMINI_API_KEY

## Outputs

- Ranked result list with match_engine, score, snippet, and explicit fallback_reason when embeddings are unavailable

## Preconditions

- Rebuildable SQLite caches reside under `.spec/cache/`.

## Postconditions

- Hybrid mode fuses FTS5 and semantic rankings via Reciprocal Rank Fusion (RRF, k=60).
- Absent `GEMINI_API_KEY` or provider unavailability degrades cleanly to lexical FTS5 fallback without crashing.

## Errors

- Graceful fallback metadata when GEMINI_API_KEY is unset or provider fails

## Requirements

### Requirement: REQ-01 (`optional`)

Where `GEMINI_API_KEY` is configured, `RAGService` SHALL embed chunks using `gemini-embedding-2-preview` with MRL `output_dimensionality = 768` and L2 normalization.

### Requirement: REQ-02 (`ubiquitous`)

Hybrid search SHALL combine FTS5 and semantic hits using Reciprocal Rank Fusion (`1 / (k + rank + 1)` with `k = 60`).

### Requirement: REQ-03 (`unwanted`)

If semantic embeddings are unavailable, then `hybrid` and `semantic` queries SHALL degrade cleanly to lexical FTS5 fallback with an explicit `fallback_reason`.

## Scenarios

#### Scenario: Graceful fallback when API key is missing
- **GIVEN** `GEMINI_API_KEY` is not set in the environment
- **WHEN** A user runs hybrid search for an existing specification keyword
- **THEN** Search succeeds using lexical FTS5 fallback and reports `fallback_reason`

## Assumptions

- Vector store `.spec/cache/vectors.db` is rebuildable and excluded from Git snapshots.

## Out Of Scope

- Hosted remote vector database services.

## Code Bindings

- `B007` → `groundcontrol.retrieval.semantic.RAGService.hybrid_search` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)
- `B109` → `groundcontrol.dashboard.pages.search.register_search_page` in `src/groundcontrol/dashboard/pages/search.py` (`resolved`)
- `B155` → `groundcontrol.retrieval.semantic.EmbeddingProvider` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)
- `B156` → `groundcontrol.retrieval.semantic.l2_normalize` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)
- `B157` → `groundcontrol.retrieval.semantic.cosine_similarity` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)
- `B158` → `groundcontrol.retrieval.semantic.chunk_text` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)
- `B159` → `groundcontrol.retrieval.semantic.GoogleEmbeddingProvider` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)
- `B160` → `groundcontrol.retrieval.semantic.VectorStore` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)
- `B161` → `groundcontrol.retrieval.semantic.RAGService` in `src/groundcontrol/retrieval/semantic.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Unified Search page exposes hybrid Google RAG search and index rebuild)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [S011 — Karpathy LLM Wiki Hierarchical Documentation Architecture](../entities/s011-karpathy-llm-wiki-hierarchical-documentation-architecture.md) (`depends_on`)
- [THM009 — Hybrid RRF Monotonicity & Lexical Fallback Theorem](../concepts/thm009-hybrid-rrf-monotonicity-lexical-fallback-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
