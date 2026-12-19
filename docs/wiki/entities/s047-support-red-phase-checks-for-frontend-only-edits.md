---
id: S047
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2ced834c1458
---

# S047 — Support red-phase checks for frontend-only edits

Let feature tasks record a failing browser scenario as compile-red evidence for frontend-only changes.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Let feature tasks record a failing browser scenario as compile-red evidence for frontend-only changes.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL let feature tasks record a failing browser scenario as compile-red evidence for frontend-only changes..

## Scenarios

#### Scenario: Approved proposal: Support red-phase checks for frontend-only edits
- **GIVEN** The static checker binds Python symbols but cannot detect missing browser gestures implemented entirely in JavaScript and CSS.
- **WHEN** the behavior described by 'Support red-phase checks for frontend-only edits' is executed
- **THEN** Let feature tasks record a failing browser scenario as compile-red evidence for frontend-only changes.

## Code Bindings

- `B282` → `groundcontrol.ir.models.BrowserRedEvidence` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B287` → `groundcontrol.services.workflows.WorkflowService.transition` in `src/groundcontrol/services/workflows.py` (`resolved`)
- `B288` → `groundcontrol.cli.commands.workflow.workflow_next` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM050 — Browser red evidence requires a failed frontend scenario](../concepts/thm050-browser-red-evidence-requires-a-failed-frontend-scenario.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
