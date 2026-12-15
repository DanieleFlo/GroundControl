---
id: S030
kind: spec
category: entities
scope: groundcontrol.testing
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: a0318c2a8064
---

# S030 — Track verification inputs separately from the semantic snapshot

Record a verification digest covering test sources, runner configuration and dependency locks. Mark verification stale when it changes while preserving the semantic snapshot.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.testing` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Record a verification digest covering test sources, runner configuration and dependency locks. Mark verification stale when it changes while preserving the semantic snapshot.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL record a verification digest covering test sources, runner configuration and dependency locks. Mark verification stale when it changes while preserving the semantic snapshot..

## Scenarios

#### Scenario: Approved proposal: Track verification inputs separately from the semantic snapshot
- **GIVEN** Editing tests/test_lean_conformance.py alone leaves the snapshot used by is_verified unchanged.
- **WHEN** the behavior described by 'Track verification inputs separately from the semantic snapshot' is executed
- **THEN** Record a verification digest covering test sources, runner configuration and dependency locks. Mark verification stale when it changes while preserving the semantic snapshot.

## Code Bindings

- `B231` → `groundcontrol.storage.repository.SpecRepository.verification_digest` in `src/groundcontrol/storage/repository.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM030 — Changed verification inputs invalidate a stable snapshot](../concepts/thm030-changed-verification-inputs-invalidate-a-stable-snapshot.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
