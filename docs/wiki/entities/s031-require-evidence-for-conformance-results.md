---
id: S031
kind: spec
category: entities
scope: groundcontrol.testing
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# S031 — Require evidence for conformance results

Match active test paths to executed pytest cases and report missing or skipped evidence separately. Add a regression with a skipped T001 and a passing unrelated test.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.testing` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Match active test paths to executed pytest cases and report missing or skipped evidence separately. Add a regression with a skipped T001 and a passing unrelated test.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL match active test paths to executed pytest cases and report missing or skipped evidence separately. Add a regression with a skipped T001 and a passing unrelated test..

## Scenarios

#### Scenario: Approved proposal: Require evidence for conformance results
- **GIVEN** Compiler._check_conformance returns aggregate test status when a differential node exists, even if its tests were skipped.
- **WHEN** the behavior described by 'Require evidence for conformance results' is executed
- **THEN** Match active test paths to executed pytest cases and report missing or skipped evidence separately. Add a regression with a skipped T001 and a passing unrelated test.

## Code Bindings

- `B232` → `groundcontrol.services.evidence.conformance_evidence` in `src/groundcontrol/services/evidence.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM031 — Missing, skipped or failed evidence prevents conformance](../concepts/thm031-missing-skipped-or-failed-evidence-prevents-conformance.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
