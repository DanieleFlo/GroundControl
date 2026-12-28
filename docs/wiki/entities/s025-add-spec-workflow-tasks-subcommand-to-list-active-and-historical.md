---
id: S025
kind: spec
category: entities
scope: groundcontrol.workflow
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM002
snapshot: 3db7ac0ccd86
---

# S025 — Add spec workflow tasks subcommand to list active and historical tasks

Preserve read-only listing of historical workflow tasks in `WorkflowService.list_tasks` while agents inspect active execution tasks via `spec todo plan tasks`.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.workflow` | **Effective Policy:** `approval_required` (from `DOM002`)

## Purpose

Preserve read-only listing of historical workflow tasks in `WorkflowService.list_tasks` while agents inspect active execution tasks via `spec todo plan tasks`.


## Requirements

### Requirement: REQ-01 (`ubiquitous`)

`WorkflowService.list_tasks()` SHALL return persisted historical workflow task records cleanly without mutating `.spec/spec.lock` or any task state.

### Requirement: REQ-02 (`ubiquitous`)

Listing and filtering active execution tasks via the CLI MUST be performed through `spec todo plan tasks` rather than retired `spec workflow tasks`.

## Scenarios

#### Scenario: List historical workflow tasks read-only
- **GIVEN** Historical workflow task records exist in `.spec/tasks/`
- **WHEN** A caller invokes `WorkflowService.list_tasks()`
- **THEN** All historical tasks are returned intact and `spec.lock` remains untouched

## Assumptions

- Approved from agent suggestion `APR-014`; CLI task tracking retired to `spec todo plan tasks` in TD-0020.

## Out Of Scope

- Mutating or deleting historical tasks from listing APIs.
- Legacy `spec workflow tasks` CLI subcommand (retired in TD-0020).

## Code Bindings

- `B311` → `groundcontrol.services.workflows.WorkflowService.list_tasks` in `src/groundcontrol/services/workflows.py` (`resolved`)

## Backlinks (Referenced By)

- [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (`parent_of`)
- [THM025 — Workflow Tasks Listing Read-Only Theorem](../concepts/thm025-workflow-tasks-listing-read-only-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
