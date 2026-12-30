---
id: S018
kind: spec
category: entities
scope: groundcontrol.storage
revision: 5
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S018 — Repository Persistence, Deterministic Snapshots, and SQLite FTS5 Search Index

Persist Git-friendly atomic JSON files under `.spec/`, compute deterministic workspace snapshots and lightweight stat-only live-sync tokens, and maintain a rebuildable SQLite FTS5 search index.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `5`
- **Scope:** `groundcontrol.storage` | **Effective Policy:** `approval_required` (from `DOM001`)


## Requirements

### Requirement: REQ-01 (`ubiquitous`)

`SpecRepository` SHALL write all authoritative JSON files atomically via temp-file replace and exclude volatile timestamps from `compute_snapshot()`.

### Requirement: REQ-02 (`ubiquitous`)

`SearchIndex` SHALL key its `entities` table by composite `PRIMARY KEY (entity_type, id)` so nodes, tasks, instructions, workflows, and wiki documents never collide.

### Requirement: REQ-03 (`ubiquitous`)

FTS5 search SHALL use `porter unicode61` stemming, stopword/punctuation-aware tiered BM25 ranking (`title > scope > body`), and compact snippets by default.

### Requirement: REQ-04 (`ubiquitous`)

The search index SHALL store wiki pages by chapter with their line range, so that a wiki query returns chapters instead of whole pages.

## Scenarios

#### Scenario: Prevent cross-namespace ID collisions in SQLite index
- **GIVEN** A test node `T001` and a task `T001` both exist during index rebuild
- **WHEN** `SearchIndex.rebuild()` populates the `entities` table
- **THEN** Both records are indexed cleanly under composite keys `('node', 'T001')` and `('task', 'T001')` without UNIQUE errors

#### Scenario: Find the chapter that answers a question
- **GIVEN** A compiled wiki with a long page
- **WHEN** The agent runs `spec wiki query`
- **THEN** At most 5 chapters are returned, each with page, line range, approximate tokens and gist

## Assumptions

- SQLite FTS5 extension is compiled into Python's standard `sqlite3` module.

## Out Of Scope

- External networked PostgreSQL/Elasticsearch storage backends.

## Code Bindings

- `B180` → `groundcontrol.storage.index.SearchIndex` in `src/groundcontrol/storage/index.py` (`resolved`)
- `B181` → `groundcontrol.storage.repository.SpecRepository` in `src/groundcontrol/storage/repository.py` (`resolved`)
- `B453` → `groundcontrol.storage.chapters.ChapterRow` in `src/groundcontrol/storage/chapters.py` (`resolved`)
- `B454` → `groundcontrol.storage.chapters.ChapterSearchIndex` in `src/groundcontrol/storage/chapters.py` (`resolved`)
- `B455` → `groundcontrol.storage.index.extract_query_terms` in `src/groundcontrol/storage/index.py` (`resolved`)

## Outgoing Relations

- `parent_of` → [S024 — Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T)](../entities/s024-disambiguate-workflow-task-id-prefix-tsk-from-test-node-id-prefi.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [DEC001 — Canonical JSON Storage with Rebuildable SQLite FTS5 Index](../comparisons/dec001-canonical-json-storage-with-rebuildable-sqlite-fts5-index.md) (`applies_to`)
- [THM018 — Timestamp-Invariant Deterministic Snapshot Theorem](../concepts/thm018-timestamp-invariant-deterministic-snapshot-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
