---
id: S013
kind: contract
category: entities
scope: groundcontrol.workflows
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM002
---

# S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates

Expose reusable Agent Workflow blueprints via CLI (`spec workflow list`, `spec workflow show`) while preserving `WorkflowService` historical state-machine compatibility with non-bypassable human and verified gates.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.workflows` | **Effective Policy:** `approval_required` (from `DOM002`)


**Chapters**

- L32-36 ~19 tok Inputs — workflow_id: str
- L38-40 ~26 tok Outputs — WorkflowDefinition blueprint JSON or historical TaskRecord (TSK-###) via WorkflowService
- L42-44 ~27 tok Preconditions — Workflow definition exists under .spec/workflows/ with declared stages and transitions.
- L46-49 ~43 tok Postconditions — Blocked tasks cannot advance until their linked approval resolves.
- L51-55 ~34 tok Errors — Task blocked awaiting human approval
- L57-77 ~260 tok Requirements — If WorkflowService.transition() is called on a task in blocked_on_approval, then the…
- L79-94 ~236 tok Scenarios — GIVEN A task reaches a stage whose transition requires gate = verified, and the workspace…
- L96-98 ~19 tok Assumptions — Workflow definitions are stored in .spec/workflows/*.json.
- L100-102 ~14 tok Out Of Scope — Distributed multi-machine task queues.

## Inputs

- workflow_id: str
- goal: str
- transition target stage and reason

## Outputs

- WorkflowDefinition blueprint JSON or historical TaskRecord (`TSK-###`) via `WorkflowService`

## Preconditions

- Workflow definition exists under `.spec/workflows/` with declared stages and transitions.

## Postconditions

- Blocked tasks cannot advance until their linked approval resolves.
- Verified gates require a passing `spec run` on the exact current workspace snapshot.

## Errors

- Task blocked awaiting human approval
- Verified gate unsatisfied on current snapshot
- Invalid transition from current stage

## Requirements

### Requirement: REQ-01 (`unwanted`)

If `WorkflowService.transition()` is called on a task in `blocked_on_approval`, then the service SHALL raise `ValueError` so human gates cannot be bypassed.

### Requirement: REQ-02 (`state_driven`)

While a transition declares `gate = verified`, `WorkflowService` SHALL reject advancement unless the latest `spec run` passed on the exact current snapshot.

### Requirement: REQ-03 (`event_driven`)

When a human rejects or requests changes on a `workflow.transition` approval, the service SHALL unblock the task back to `active` in its prior stage and record the decision in `task.history`.

### Requirement: REQ-04 (`ubiquitous`)

`WorkflowService.get_current()` MUST remain idempotent and read-only even while a task is `blocked_on_approval`.

### Requirement: REQ-05 (`ubiquitous`)

The `spec workflow` CLI group SHALL expose only Agent Workflow blueprint commands (`list` and read-only `show <workflow_id>`); legacy task-execution CLI subcommands are retired in favor of `spec todo`.

## Scenarios

#### Scenario: Block unverified task at verified gate
- **GIVEN** A task reaches a stage whose transition requires `gate = verified`, and the workspace snapshot is unverified
- **WHEN** WorkflowService.transition is called
- **THEN** The transition is rejected with a verified-gate error and the task stays in its current stage

#### Scenario: Unblock task cleanly on human gate rejection
- **GIVEN** A task is in `blocked_on_approval` awaiting a human gate
- **WHEN** The supervisor rejects the approval in `/approvals`
- **THEN** The task transitions back to `active` in its current stage and records the rejection in history

#### Scenario: Inspect Agent Workflow blueprint via CLI
- **GIVEN** Built-in Agent Workflow blueprints exist
- **WHEN** An agent inspects workflow definitions from the CLI
- **THEN** `spec workflow list` and `spec workflow show feature` return the blueprint JSON, while legacy task commands are absent

## Assumptions

- Workflow definitions are stored in `.spec/workflows/*.json`.

## Out Of Scope

- Distributed multi-machine task queues.

## Code Bindings

- `B011` → `groundcontrol.services.workflows.WorkflowService.transition` in `src/groundcontrol/services/workflows.py` (`resolved`)
- `B063` → `groundcontrol.cli.commands.workflow.instructions_list` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)
- `B064` → `groundcontrol.cli.commands.workflow.instructions_create` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)
- `B065` → `groundcontrol.cli.commands.workflow.instructions_query` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)
- `B067` → `groundcontrol.cli.commands.workflow.workflow_list` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)
- `B112` → `groundcontrol.dashboard.pages.workflows.register_workflows_pages` in `src/groundcontrol/dashboard/pages/workflows.py` (`resolved`)
- `B176` → `groundcontrol.services.workflows.default_workflows` in `src/groundcontrol/services/workflows.py` (`resolved`)
- `B177` → `groundcontrol.services.workflows.WorkflowService` in `src/groundcontrol/services/workflows.py` (`resolved`)
- `B310` → `groundcontrol.cli.commands.workflow.workflow_show` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md) (Workflow human gates use the HITL approval notification pipeline)
- `refines` → [S006 — Generalized Multi-Category Human-in-the-Loop Approvals](../entities/s006-generalized-multi-category-human-in-the-loop-approvals.md) (Workflow human gates are a first-class approval category)
- `depends_on` → [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md) (Verified workflow gates depend on passing `spec run` snapshots)
- `parent_of` → [S025 — Add spec workflow tasks subcommand to list active and historical tasks](../entities/s025-add-spec-workflow-tasks-subcommand-to-list-active-and-historical.md)

## Backlinks (Referenced By)

- [DOM002 — Governance & Human-in-the-Loop Approvals](../entities/dom002-governance-human-in-the-loop-approvals.md) (`parent_of`)
- [THM013 — Non-Bypassable Workflow State Machine Gates Theorem](../concepts/thm013-non-bypassable-workflow-state-machine-gates-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)
- [S062 — Browser regression script for explorers fails on the committed version](../entities/s062-browser-regression-script-for-explorers-fails-on-the-committed-v.md) (`constrains`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
