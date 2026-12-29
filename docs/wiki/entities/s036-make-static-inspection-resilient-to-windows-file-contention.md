---
id: S036
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# S036 — Make static inspection resilient to Windows file contention

Avoid unchanged binding writes in inspect and retry transient sharing errors with a bounded delay. Add a Windows regression test and preserve permanent permission errors.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Avoid unchanged binding writes in inspect and retry transient sharing errors with a bounded delay. Add a Windows regression test and preserve permanent permission errors.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL avoid unchanged binding writes in inspect and retry transient sharing errors with a bounded delay. Add a Windows regression test and preserve permanent permission errors..

## Scenarios

#### Scenario: Approved proposal: Make static inspection resilient to Windows file contention
- **GIVEN** After R040, spec inspect failed in os.replace on B018.json with WinError 5, then passed on retry. Inspection rewrites binding files even on a verified snapshot.
- **WHEN** the behavior described by 'Make static inspection resilient to Windows file contention' is executed
- **THEN** Avoid unchanged binding writes in inspect and retry transient sharing errors with a bounded delay. Add a Windows regression test and preserve permanent permission errors.

## Code Bindings

- `B242` → `groundcontrol.services.compiler.SpecCompiler._check_bindings_and_coverage` in `src/groundcontrol/services/compiler.py` (`resolved`)
- `B243` → `groundcontrol.storage.repository.SpecRepository._atomic_write_text` in `src/groundcontrol/storage/repository.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM036 — Unchanged binding evidence requires no write](../concepts/thm036-unchanged-binding-evidence-requires-no-write.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
