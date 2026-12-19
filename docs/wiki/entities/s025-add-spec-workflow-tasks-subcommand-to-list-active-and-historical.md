---
id: S025
kind: spec
category: entities
scope: groundcontrol.workflow
revision: 3
status: active
effective_policy: approval_required
policy_source: DOM002
snapshot: 2ced834c1458
---

# S025 — Add spec workflow tasks subcommand to list active and historical tasks

Provide a dedicated read-only `spec workflow tasks` CLI subcommand to list and filter active, blocked, completed, and cancelled workflow tasks.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol.workflow` | **Effective Policy:** `approval_required` (from `DOM002`)

## Purpose

Provide a dedicated read-only `spec workflow tasks` CLI subcommand to list and filter active, blocked, completed, and cancelled workflow tasks.


## Requirements

### Requirement: REQ-01 (`event_driven`)

When an agent runs `spec workflow tasks [--state <state>] [--workflow <wf_id>]`, the CLI SHALL return compact task summaries filtered strictly by the supplied criteria.

### Requirement: REQ-02 (`ubiquitous`)

`spec workflow tasks` MUST be strictly read-only and MUST NOT mutate `.spec/spec.lock` or any task state.

## Scenarios

#### Scenario: Filter workflow tasks by state
- **GIVEN** Workspace contains one `active` task and one `completed` task
- **WHEN** An agent runs `spec workflow tasks --state active`
- **THEN** Only the active task is returned with exit code 0 and `spec.lock` remains untouched

## Assumptions

- Approved from agent suggestion `APR-014`.

## Out Of Scope

- Mutating or deleting tasks from the listing subcommand.

## Code Bindings

- `B193` → `groundcontrol.cli.commands.workflow.workflow_tasks` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)

## Backlinks (Referenced By)

- [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (`parent_of`)
- [THM025 — Workflow Tasks Listing Read-Only Theorem](../concepts/thm025-workflow-tasks-listing-read-only-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
