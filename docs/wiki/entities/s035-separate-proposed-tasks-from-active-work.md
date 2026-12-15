---
id: S035
kind: spec
category: entities
scope: groundcontrol.workflow
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2c32f2508d12
---

# S035 — Separate proposed tasks from active work

Add a proposed state and explicit activation in CLI and dashboard. Show proposals separately from active work, allow deferral of untouched tasks with history preserved and keep existing approval gates on activation.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.workflow` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Add a proposed state and explicit activation in CLI and dashboard. Show proposals separately from active work, allow deferral of untouched tasks with history preserved and keep existing approval gates on activation.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL add a proposed state and explicit activation in CLI and dashboard. Show proposals separately from active work, allow deferral of untouched tasks with history preserved and keep existing approval gates on activation..

## Scenarios

#### Scenario: Approved proposal: Separate proposed tasks from active work
- **GIVEN** Tasks created for discussion appear as active in the dashboard and bootstrap even when implementation has not started. The three deferred proposals TSK-014 through TSK-016 illustrate the ambiguity.
- **WHEN** the behavior described by 'Separate proposed tasks from active work' is executed
- **THEN** Add a proposed state and explicit activation in CLI and dashboard. Show proposals separately from active work, allow deferral of untouched tasks with history preserved and keep existing approval gates on activation.

## Code Bindings

- `B240` → `groundcontrol.services.workflows.WorkflowService.set_proposed` in `src/groundcontrol/services/workflows.py` (`resolved`)
- `B241` → `groundcontrol.cli.commands.workflow.workflow_schedule` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM035 — Proposals require activation and ordinary gates](../concepts/thm035-proposals-require-activation-and-ordinary-gates.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
