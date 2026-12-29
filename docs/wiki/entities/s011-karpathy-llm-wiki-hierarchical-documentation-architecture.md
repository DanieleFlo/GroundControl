---
id: S011
kind: contract
category: entities
scope: groundcontrol.wiki
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# S011 — Karpathy LLM Wiki Hierarchical Documentation Architecture

Organize repository documentation as a three-layer compounding Karpathy LLM Wiki (`docs/raw/`, `docs/wiki/`, `docs/index.md`, `docs/log.md`) optimized for token-efficient agent retrieval.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.wiki` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Organize repository documentation as a three-layer compounding Karpathy LLM Wiki (`docs/raw/`, `docs/wiki/`, `docs/index.md`, `docs/log.md`) optimized for token-efficient agent retrieval.


## Inputs

- Authoritative IR nodes/edges/instructions/workflows, optional raw sources for ingestion, query/read parameters

## Outputs

- Compiled OpenSpec/EARS wiki pages under `docs/wiki/`, routing catalog `docs/index.md`, append-only `docs/log.md`, generated `AGENTS.md`, and lint health report

## Preconditions

- `docs/raw/` is strictly immutable once ingested.

## Postconditions

- Repeated `spec wiki compile` runs never modify `docs/raw/` or `docs/wiki/summaries/`.
- `spec wiki lint` passes iff broken links, unindexed pages, missing summaries, stale pages, and contradictions are all zero.
- Progressive disclosure (`summary | outline | full`) obeys `summary <= outline <= full <= max_tokens`.

## Errors

- INGEST_ERROR: missing source or duplicate raw filename
- Wiki lint failure when any health counter > 0

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Layer 1 raw sources in `docs/raw/` MUST remain immutable across all `spec wiki compile` runs.

### Requirement: REQ-02 (`ubiquitous`)

`spec wiki compile` SHALL generate interconnected Markdown pages (using OpenSpec/EARS structure for SDD v1 specs), rebuild `docs/index.md`, update `AGENTS.md`, and index Layer 2 pages into SQLite FTS5.

### Requirement: REQ-03 (`event_driven`)

When an agent queries or reads the wiki, the system SHALL rank `docs/index.md` matches via IDF + title boost and support `--hops` graph expansion plus 3-level progressive disclosure (`summary`, `outline`, `full`).

## Scenarios

#### Scenario: Compile and lint wiki with zero issues
- **GIVEN** An initialized project with active specifications and ingested raw docs
- **WHEN** `spec wiki compile` followed by `spec wiki lint` executes
- **THEN** `docs/raw/` is unchanged, `docs/index.md` indexes all compiled pages, and `lint` reports 0 issues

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
- `B174` → `groundcontrol.services.wiki.slugify` in `src/groundcontrol/services/wiki.py` (`resolved`)
- `B175` → `groundcontrol.services.wiki.WikiService` in `src/groundcontrol/services/wiki.py` (`resolved`)
- `B186` → `groundcontrol.services.wiki.WikiService.compile_agents_md` in `src/groundcontrol/services/wiki.py` (`resolved`)
- `B187` → `groundcontrol.services.engine.GroundControlEngine.generate_docs` in `src/groundcontrol/services/engine.py` (`resolved`)
- `B191` → `groundcontrol.cli.commands.wiki.wiki_read` in `src/groundcontrol/cli/commands/wiki.py` (`resolved`)
- `B418` → `groundcontrol.services.wiki_pages.NodePageRenderer` in `src/groundcontrol/services/wiki_pages.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Dashboard /docs page provides interactive LLM Wiki Explorer)
- `depends_on` → [S009 — Documentation RAG and Hybrid Search via Google Gemini Embedding 2](../entities/s009-documentation-rag-and-hybrid-search-via-google-gemini-embedding-.md) (Wiki query fuses index.md routing with hybrid Google Gemini Embedding 2 RAG)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [S022 — Agent Friction Notes and Frontend Improvement Notifications](../entities/s022-agent-friction-notes-and-frontend-improvement-notifications.md) (`depends_on`)
- [THM011 — Three-Layer LLM Wiki Immutability & Lint Soundness Theorem](../concepts/thm011-three-layer-llm-wiki-immutability-lint-soundness-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
