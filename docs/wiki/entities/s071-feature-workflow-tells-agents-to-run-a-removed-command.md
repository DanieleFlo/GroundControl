---
id: S071
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S071 — Feature workflow tells agents to run a removed command

Describe how to record browser red evidence in the Todo plan, and update the stored feature workflow and its test.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL describe how to record browser red evidence in the Todo plan, and update the stored feature workflow and its test..

## Scenarios

#### Scenario: Approved proposal: Feature workflow tells agents to run a removed command
- **GIVEN** BROWSER_RED_INSTRUCTION in src/groundcontrol/services/workflows.py, installed by spec init in every project, asks for 'spec workflow next --browser-red-evidence', but the spec workflow group only has list and show.
- **WHEN** the behavior described by 'Feature workflow tells agents to run a removed command' is executed
- **THEN** Describe how to record browser red evidence in the Todo plan, and update the stored feature workflow and its test.

## Outgoing Relations

- `constrains` → [S047 — Support red-phase checks for frontend-only edits](../entities/s047-support-red-phase-checks-for-frontend-only-edits.md) (The instruction of the feature workflow tells agents how to record the evidence of S047.)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM050 — Browser red evidence requires a failed frontend scenario](../concepts/thm050-browser-red-evidence-requires-a-failed-frontend-scenario.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
