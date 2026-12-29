---
id: S060
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# S060 — Reject unknown top-level keys in spec node update patches

Fail with a clear error when a patch has unknown top-level keys, and do not create a revision when the diff is empty.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Fail with a clear error when a patch has unknown top-level keys, and do not create a revision when the diff is empty.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL fail with a clear error when a patch has unknown top-level keys, and do not create a revision when the diff is empty..

## Scenarios

#### Scenario: Approved proposal: Reject unknown top-level keys in spec node update patches
- **GIVEN** spec node update S044 --file patch.json with requirements at the top level instead of under payload returned ok, status applied and a new revision, with no warnings, but changed nothing. TD-0032 was closed with R29 missing from S044 as a result.
- **WHEN** the behavior described by 'Reject unknown top-level keys in spec node update patches' is executed
- **THEN** Fail with a clear error when a patch has unknown top-level keys, and do not create a revision when the diff is empty.

## Code Bindings

- `B367` → `SpecificationService.update_node` in `src/groundcontrol/services/specifications.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM073 — Node updates reject unknown keys and skip empty changes](../concepts/thm073-node-updates-reject-unknown-keys-and-skip-empty-changes.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
