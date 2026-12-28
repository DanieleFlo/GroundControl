---
id: S024
kind: spec
category: entities
scope: groundcontrol.cli
revision: 3
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3db7ac0ccd86
---

# S024 — Disambiguate workflow task ID prefix (TSK-) from test node ID prefix (T)

Use strictly disjoint `TSK-` prefixes for workflow task IDs alongside the composite `(entity_type, id)` primary key so workflow tasks never collide with `T###` test node IDs in storage, search, logs, or UI.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol.cli` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Use strictly disjoint `TSK-` prefixes for workflow task IDs alongside the composite `(entity_type, id)` primary key so workflow tasks never collide with `T###` test node IDs in storage, search, logs, or UI.


## Requirements

### Requirement: REQ-01 (`ubiquitous`)

`SpecRepository.next_task_id()` SHALL generate workflow task identifiers with the prefix `TSK-` (e.g. `TSK-001`) strictly disjoint from test node IDs (`T001`).

### Requirement: REQ-02 (`ubiquitous`)

Existing historical tasks with legacy `T###` IDs MUST remain readable and co-exist safely via `SearchIndex` composite `(entity_type, id)` keys.

## Scenarios

#### Scenario: Start new workflow task without colliding with T001 test node
- **GIVEN** A workspace contains test node `T001`
- **WHEN** An agent runs `spec workflow start feature --task 'New goal'`
- **THEN** The new task receives ID `TSK-001` and `SearchIndex.rebuild()` succeeds with zero UNIQUE conflicts

## Assumptions

- Approved from agent suggestion `APR-013`.

## Out Of Scope

- Retroactively renaming historical archived task JSON files.

## Code Bindings

- `B192` → `groundcontrol.storage.repository.SpecRepository` in `src/groundcontrol/storage/repository.py` (`resolved`)

## Backlinks (Referenced By)

- [S018 — Repository Persistence, Deterministic Snapshots, and SQLite FTS5 Search Index](../entities/s018-repository-persistence-deterministic-snapshots-and-sqlite-fts5-s.md) (`parent_of`)
- [THM024 — Task Prefix Disjoint From Test Prefix Theorem](../concepts/thm024-task-prefix-disjoint-from-test-prefix-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
