---
id: S037
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2ced834c1458
---

# S037 — Make snapshot verification portable across Git line endings

Normalize line endings for bound text and Lean files when hashing and add cross-platform snapshot regression tests.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Normalize line endings for bound text and Lean files when hashing and add cross-platform snapshot regression tests.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL normalize line endings for bound text and Lean files when hashing and add cross-platform snapshot regression tests..

## Scenarios

#### Scenario: Approved proposal: Make snapshot verification portable across Git line endings
- **GIVEN** The identical dev tree produces a0318c2a8064 locally and 968e2b6b45ac in git archive due to CRLF conversion. This flags 94 stale wiki pages.
- **WHEN** the behavior described by 'Make snapshot verification portable across Git line endings' is executed
- **THEN** Normalize line endings for bound text and Lean files when hashing and add cross-platform snapshot regression tests.

## Code Bindings

- `B244` → `groundcontrol.storage.repository.SpecRepository._portable_text` in `src/groundcontrol/storage/repository.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM037 — CRLF and LF produce identical normalized input at each line break](../concepts/thm037-crlf-and-lf-produce-identical-normalized-input-at-each-line-brea.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
