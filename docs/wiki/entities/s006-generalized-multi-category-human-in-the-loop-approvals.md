---
id: S006
kind: spec
category: entities
scope: groundcontrol.approvals
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM002
---

# S006 — Generalized Multi-Category Human-in-the-Loop Approvals

Reuse a single unified HITL notification, diff, and freshness approval pipeline across all operational governance categories.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.approvals` | **Effective Policy:** `approval_required` (from `DOM002`)


**Chapters**

- L28-30 ~41 tok Constraints — Supported categories: spec_modification, formal_modification, process_modification…
- L32-48 ~217 tok Requirements — All approval categories (spec_modification, formal_modification, process_modification…
- L50-60 ~143 tok Scenarios — GIVEN Approvals exist for spec_modification, process_modification, and workflow_human_gate
- L62-64 ~25 tok Assumptions — Category gating modes are configured in .spec/config.json under approval_modes.
- L66-68 ~17 tok Out Of Scope — Custom third-party webhook ticketing integrations.

## Constraints

- Supported categories: spec_modification, formal_modification, process_modification, workflow_human_gate, high_impact_action, agent_decision_request.

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

All approval categories (`spec_modification`, `formal_modification`, `process_modification`, `workflow_human_gate`, `high_impact_action`, `agent_decision_request`) SHALL share the identical pending-only and revision-freshness gate.

### Requirement: REQ-02 (`event_driven`)

When any gated category triggers an approval, the system SHALL persist the request in `.spec/approvals/` and surface it in the unified `/approvals` queue.

### Requirement: REQ-03 (`optional`)

Where a request revises an earlier one, it SHALL reference that request, which MUST exist and share a target, and the page SHALL show the earlier feedback beside the new proposal.

### Requirement: REQ-04 (`optional`)

Where a request names the Todo it serves, pending requests of the same Todo SHALL be shown together and decided one at a time.

## Scenarios

#### Scenario: Consistent freshness gate across categories
- **GIVEN** Approvals exist for `spec_modification`, `process_modification`, and `workflow_human_gate`
- **WHEN** Each approval is evaluated for execution
- **THEN** Every category executes if and only if `status == pending` and all expected revisions match

#### Scenario: Revise after feedback
- **GIVEN** A request whose reviewer asked for changes
- **WHEN** The agent submits a new request that revises it
- **THEN** The page shows the reviewer's feedback and what differs from the earlier proposal

## Assumptions

- Category gating modes are configured in `.spec/config.json` under `approval_modes`.

## Out Of Scope

- Custom third-party webhook ticketing integrations.

## Code Bindings

- `B038` → `groundcontrol.cli.commands.approvals.approvals_list` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B039` → `groundcontrol.cli.commands.approvals.approvals_get` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B040` → `groundcontrol.cli.commands.approvals.approvals_approve` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B041` → `groundcontrol.cli.commands.approvals.approvals_reject` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B043` → `groundcontrol.cli.commands.approvals.approvals_wait` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B044` → `groundcontrol.cli.commands.approvals.runs_list` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B045` → `groundcontrol.cli.commands.approvals.runs_get` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B046` → `groundcontrol.cli.commands.approvals.index_status` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B047` → `groundcontrol.cli.commands.approvals.index_rebuild` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B481` → `groundcontrol.cli.runtime.approval_links` in `src/groundcontrol/cli/runtime.py` (`resolved`)

## Outgoing Relations

- `refines` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md) (Extends approval gating to multiple categories)

## Backlinks (Referenced By)

- [DOM002 — Governance & Human-in-the-Loop Approvals](../entities/dom002-governance-human-in-the-loop-approvals.md) (`parent_of`)
- [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (`refines`)
- [S022 — Agent Friction Notes and Frontend Improvement Notifications](../entities/s022-agent-friction-notes-and-frontend-improvement-notifications.md) (`refines`)
- [THM006 — Multi-Category Uniform HITL Freshness Gate Theorem](../concepts/thm006-multi-category-uniform-hitl-freshness-gate-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
