---
id: S011
kind: contract
category: entities
scope: groundcontrol.wiki
revision: 5
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S011 — Karpathy LLM Wiki Hierarchical Documentation Architecture

Organize repository documentation as a three-layer compounding Karpathy LLM Wiki (`docs/raw/`, `docs/wiki/`, `docs/index.md`, `docs/log.md`) optimized for token-efficient agent retrieval.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `5`
- **Scope:** `groundcontrol.wiki` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L40-42 ~30 tok Inputs — Authoritative IR nodes/edges/instructions/workflows, optional raw sources for ingestion…
- L44-46 ~60 tok Outputs — Compiled OpenSpec/EARS wiki pages under docs/wiki/, guides composed from chapters…
- L48-50 ~17 tok Preconditions — docs/raw/ is strictly immutable once ingested.
- L52-58 ~150 tok Postconditions — Repeated spec wiki compile runs never modify docs/raw/ or docs/wiki/summaries/.
- L60-64 ~59 tok Errors — INGEST_ERROR: missing source or duplicate raw filename
- L68-70 ~33 tok Requirement: REQ-01 (`ubiquitous`) — Layer 1 raw sources in docs/raw/ MUST remain immutable across all spec wiki compile runs.
- L72-74 ~60 tok Requirement: REQ-02 (`ubiquitous`) — spec wiki compile SHALL generate interconnected Markdown pages (using OpenSpec/EARS…
- L76-78 ~63 tok Requirement: REQ-03 (`event_driven`) — When an agent queries or reads the wiki, the system SHALL rank docs/index.md matches via…
- L80-82 ~91 tok Requirement: REQ-04 (`event_driven`) — When an agent writes a chapter with a page, a title and a text, the system SHALL store it…
- L84-86 ~58 tok Requirement: REQ-05 (`ubiquitous`) — The system SHALL compute line ranges only from the final text of each file, ignoring…
- L88-90 ~73 tok Requirement: REQ-06 (`ubiquitous`) — Indexes SHALL show for each listed chapter its first and last line, approximate tokens…
- L92-94 ~54 tok Requirement: REQ-07 (`event_driven`) — When an agent reads a page, the system SHALL accept a chapter ID or a line range. If a…
- L96-98 ~43 tok Requirement: REQ-08 (`state_driven`) — While a specification has a newer revision than the one stored with a chapter about it…
- L100-102 ~70 tok Requirement: REQ-09 (`ubiquitous`) — The system SHALL write docs/log.md without agent action: wiki changes, lint results only…
- L104-120 ~209 tok Scenarios — GIVEN An initialized project with active specifications and ingested raw docs
- L122-124 ~37 tok Assumptions — Compiled Layer 2 pages under docs/wiki/{overviews,entities,concepts,comparisons}/ are…
- L126-128 ~22 tok Out Of Scope — Hand-editing compiled Layer 2 pages without updating authoritative IR.

## Inputs

- Authoritative IR nodes/edges/instructions/workflows, optional raw sources for ingestion, query/read parameters

## Outputs

- Compiled OpenSpec/EARS wiki pages under `docs/wiki/`, guides composed from chapters, routing catalog `docs/index.md` with one chapter index per category, append-only `docs/log.md`, generated `AGENTS.md`, and lint health report

## Preconditions

- `docs/raw/` is strictly immutable once ingested.

## Postconditions

- Repeated `spec wiki compile` runs never modify `docs/raw/` or `docs/wiki/summaries/`.
- `spec wiki lint` passes iff broken links, unindexed pages, missing summaries, stale pages, wrong line ranges, and contradictions are all zero.
- Progressive disclosure (`summary | outline | full`) obeys `summary <= outline <= full <= max_tokens`.
- The snapshot appears only in `docs/index.md`, so editing one specification changes only the pages whose text changes and the indexes.
- Every published line range starts at its chapter heading and ends before the next chapter of the same level.

## Errors

- INGEST_ERROR: missing source or duplicate raw filename
- Wiki lint failure when any health counter > 0
- Validation error on an empty chapter title or text, a title or subtitle with a line break, or an unknown specification

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Layer 1 raw sources in `docs/raw/` MUST remain immutable across all `spec wiki compile` runs.

### Requirement: REQ-02 (`ubiquitous`)

`spec wiki compile` SHALL generate interconnected Markdown pages (using OpenSpec/EARS structure for SDD v1 specs), rebuild `docs/index.md`, update `AGENTS.md`, and index Layer 2 pages into SQLite FTS5.

### Requirement: REQ-03 (`event_driven`)

When an agent queries or reads the wiki, the system SHALL rank `docs/index.md` matches via IDF + title boost and support `--hops` graph expansion plus 3-level progressive disclosure (`summary`, `outline`, `full`).

### Requirement: REQ-04 (`event_driven`)

When an agent writes a chapter with a page, a title and a text, the system SHALL store it under `.spec/wiki/` and compose the Markdown page, line ranges and indexes itself. The subtitle MUST be optional. Writing an existing title SHALL replace that chapter, and headings in the text SHALL be shifted below the chapter level.

### Requirement: REQ-05 (`ubiquitous`)

The system SHALL compute line ranges only from the final text of each file, ignoring headings inside code fences, and `spec wiki lint` MUST report every listed range that does not match its file.

### Requirement: REQ-06 (`ubiquitous`)

Indexes SHALL show for each listed chapter its first and last line, approximate tokens, and its subtitle or first sentence. `docs/index.md` SHALL stay short and link one chapter index per category, and long pages SHALL start with their own chapter list.

### Requirement: REQ-07 (`event_driven`)

When an agent reads a page, the system SHALL accept a chapter ID or a line range. If a whole page exceeds the token limit, it SHALL return the chapter list instead of cut text.

### Requirement: REQ-08 (`state_driven`)

While a specification has a newer revision than the one stored with a chapter about it, the index SHALL mark that chapter for review.

### Requirement: REQ-09 (`ubiquitous`)

The system SHALL write `docs/log.md` without agent action: wiki changes, lint results only when they change, and a summary of reads and queries at each compile. It MUST NOT write the text of queries there, and existing entries MUST be kept.

## Scenarios

#### Scenario: Compile and lint wiki with zero issues
- **GIVEN** An initialized project with active specifications and ingested raw docs
- **WHEN** `spec wiki compile` followed by `spec wiki lint` executes
- **THEN** `docs/raw/` is unchanged, `docs/index.md` indexes all compiled pages, and `lint` reports 0 issues

#### Scenario: Write a chapter from title and text
- **GIVEN** A guide page with chapters
- **WHEN** `spec wiki write` runs with a title and a text
- **THEN** The page, its line ranges and the indexes are updated without a full compile
- **AND** The agent supplied no line number, file path or index entry

#### Scenario: Choose a chapter before reading
- **GIVEN** An index entry with lines, tokens and subtitle
- **WHEN** The agent reads only the listed lines
- **THEN** It receives exactly that chapter

## Assumptions

- Compiled Layer 2 pages under `docs/wiki/{overviews,entities,concepts,comparisons}/` are deterministically regenerable from `.spec/`.

## Out Of Scope

- Hand-editing compiled Layer 2 pages without updating authoritative IR.

## Code Bindings

- `B009` → `groundcontrol.services.wiki.WikiService.compile_wiki` in `src/groundcontrol/services/wiki.py` (`resolved`)
- `B057` → `groundcontrol.cli.commands.wiki.wiki_compile` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B058` → `groundcontrol.cli.commands.wiki.wiki_ingest` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B059` → `groundcontrol.cli.commands.wiki.wiki_query` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B060` → `groundcontrol.cli.commands.wiki.wiki_lint` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B061` → `groundcontrol.cli.commands.wiki.wiki_index` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B062` → `groundcontrol.cli.commands.wiki.wiki_log` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B104` → `groundcontrol.dashboard.pages.docs.register_docs_page` in `src/groundcontrol/dashboard/pages/docs.py` (`resolved`)
- `B175` → `groundcontrol.services.wiki.WikiService` in `src/groundcontrol/services/wiki.py` (`resolved`)
- `B186` → `groundcontrol.services.wiki.WikiService.compile_agents_md` in `src/groundcontrol/services/wiki.py` (`resolved`)
- `B187` → `groundcontrol.services.engine.GroundControlEngine.generate_docs` in `src/groundcontrol/services/engine.py` (`resolved`)
- `B191` → `groundcontrol.cli.commands.wiki.wiki_read` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B418` → `groundcontrol.services.wiki_pages.NodePageRenderer` in `src/groundcontrol/services/wiki_pages.py` (`resolved`)
- `B425` → `groundcontrol.services.wiki_layout.WikiLayout` in `src/groundcontrol/services/wiki_layout.py` (`resolved`)
- `B426` → `groundcontrol.services.wiki_sections.Section` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B427` → `groundcontrol.services.wiki_sections.estimate_tokens` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B428` → `groundcontrol.services.wiki_sections.slugify` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B429` → `groundcontrol.services.wiki_sections.chapter_slug` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B430` → `groundcontrol.services.wiki_sections.shorten` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B431` → `groundcontrol.services.wiki_sections.shift_headings` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B432` → `groundcontrol.services.wiki_sections.scan_sections` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B433` → `groundcontrol.services.wiki_sections.chapters` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B434` → `groundcontrol.services.wiki_sections.introduction` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B435` → `groundcontrol.services.wiki_sections.add_chapter_list` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B436` → `groundcontrol.services.wiki_sections.own_chapter_list` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B437` → `groundcontrol.services.wiki_sections.listed_range` in `src/groundcontrol/services/wiki_sections.py` (`resolved`)
- `B438` → `groundcontrol.services.wiki_chapters.ChapterService` in `src/groundcontrol/services/wiki_chapters.py` (`resolved`)
- `B439` → `groundcontrol.services.wiki_chapters.outdated_chapters` in `src/groundcontrol/services/wiki_chapters.py` (`resolved`)
- `B440` → `groundcontrol.services.wiki_index.page_summary` in `src/groundcontrol/services/wiki_index.py` (`resolved`)
- `B441` → `groundcontrol.services.wiki_index.IndexedPage` in `src/groundcontrol/services/wiki_index.py` (`resolved`)
- `B442` → `groundcontrol.services.wiki_index.WikiIndex` in `src/groundcontrol/services/wiki_index.py` (`resolved`)
- `B443` → `groundcontrol.services.wiki_reading.read_level` in `src/groundcontrol/services/wiki_reading.py` (`resolved`)
- `B444` → `groundcontrol.services.wiki_reading.read_chapter` in `src/groundcontrol/services/wiki_reading.py` (`resolved`)
- `B445` → `groundcontrol.services.wiki_reading.read_lines` in `src/groundcontrol/services/wiki_reading.py` (`resolved`)
- `B446` → `groundcontrol.services.wiki_query.WikiQueryService` in `src/groundcontrol/services/wiki_query.py` (`resolved`)
- `B447` → `groundcontrol.services.wiki_pages.render_guide` in `src/groundcontrol/services/wiki_pages.py` (`resolved`)
- `B448` → `groundcontrol.cli.commands.wiki.wiki_write` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B449` → `groundcontrol.cli.commands.wiki.wiki_move` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B450` → `groundcontrol.cli.commands.wiki.wiki_remove` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B451` → `groundcontrol.ir.wiki.Chapter` in `src/groundcontrol/ir/wiki.py` (`resolved`)
- `B452` → `groundcontrol.ir.wiki.Guide` in `src/groundcontrol/ir/wiki.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Dashboard /docs page provides interactive LLM Wiki Explorer)
- `depends_on` → [S009 — Documentation RAG and Hybrid Search via Google Gemini Embedding 2](../entities/s009-documentation-rag-and-hybrid-search-via-google-gemini-embedding-.md) (Wiki query fuses index.md routing with hybrid Google Gemini Embedding 2 RAG)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [S022 — Agent Friction Notes and Frontend Improvement Notifications](../entities/s022-agent-friction-notes-and-frontend-improvement-notifications.md) (`depends_on`)
- [THM011 — Three-Layer LLM Wiki Immutability & Lint Soundness Theorem](../concepts/thm011-three-layer-llm-wiki-immutability-lint-soundness-theorem.md) (`formalizes`)
- [THM090 — Chapter ranges are valid, ordered and move together](../concepts/thm090-chapter-ranges-are-valid-ordered-and-move-together.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
