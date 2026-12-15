---
id: S034
kind: spec
category: entities
scope: groundcontrol.workflow
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3e0f08e79c1a
---

# S034 — Capture requirement changes after the specification stage

Support a requirement-change checkpoint from implementation and verification. Record the new requirement, linked spec revision, acceptance scenario and test before resuming implementation. Keep editorial fixes separate and preserve approval gates.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.workflow` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Support a requirement-change checkpoint from implementation and verification. Record the new requirement, linked spec revision, acceptance scenario and test before resuming implementation. Keep editorial fixes separate and preserve approval gates.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL support a requirement-change checkpoint from implementation and verification. Record the new requirement, linked spec revision, acceptance scenario and test before resuming implementation. Keep editorial fixes separate and preserve approval gates..

## Scenarios

#### Scenario: Approved proposal: Capture requirement changes after the specification stage
- **GIVEN** Returning from verification to implementation allowed a new route-specific loading requirement to enter code before the affected SDD specification was updated.
- **WHEN** the behavior described by 'Capture requirement changes after the specification stage' is executed
- **THEN** Support a requirement-change checkpoint from implementation and verification. Record the new requirement, linked spec revision, acceptance scenario and test before resuming implementation. Keep editorial fixes separate and preserve approval gates.

## Code Bindings

- `B238` → `groundcontrol.services.workflows.WorkflowService.requirement_change` in `src/groundcontrol/services/workflows.py` (`resolved`)
- `B239` → `groundcontrol.cli.commands.workflow.workflow_change` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM034 — Requirement checkpoints preserve existing workflow gates](../concepts/thm034-requirement-checkpoints-preserve-existing-workflow-gates.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
