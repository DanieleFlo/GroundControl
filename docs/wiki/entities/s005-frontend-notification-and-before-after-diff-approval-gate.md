---
id: S005
kind: contract
category: entities
scope: groundcontrol.approvals
revision: 3
status: active
effective_policy: approval_required
policy_source: DOM002
snapshot: 2ced834c1458
---

# S005 — Frontend Notification and Before/After Diff Approval Gate

Gate modifications to protected (`approval_required` / `immutable`) specifications through frontend notifications with deterministic Before/After diffs and anti-stale revision checks.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol.approvals` | **Effective Policy:** `approval_required` (from `DOM002`)

## Purpose

Gate modifications to protected (`approval_required` / `immutable`) specifications through frontend notifications with deterministic Before/After diffs and anti-stale revision checks.


## Inputs

- node_id: str
- patch: dict
- expected_revision: int
- rationale: str

## Outputs

- Pending ApprovalRequest (`APR-###`) with structured Before/After diff and NotificationEvent, or executed mutation on human consent

## Preconditions

- Target node exists and has effective policy `approval_required` or `immutable`.

## Postconditions

- Protected entities are never mutated directly without an approved fresh ticket.
- Approval execution verifies `expected_revisions` and rejects drifted proposals with `REVISION_CONFLICT`.

## Errors

- REVISION_CONFLICT: target entity revision changed since proposal creation
- INVALID_STATE: ticket is no longer pending

## Requirements

### Requirement: REQ-01 (`event_driven`)

When an agent proposes updating a protected entity, the system SHALL create a pending `ApprovalRequest` and emit a notification instead of mutating immediately.

### Requirement: REQ-02 (`ubiquitous`)

The approval UI MUST display deterministic Before/After field diffs visually separated from untrusted agent rationale.

### Requirement: REQ-03 (`unwanted`)

If any target entity revision drifted before approval execution, then `ApprovalService` SHALL mark the proposal stale and reject execution with `REVISION_CONFLICT`.

### Requirement: REQ-04 (`event_driven`)

When a human selects Approve & Apply, Request Changes, or Reject, the system SHALL record the decision and structured feedback immutably.

## Scenarios

#### Scenario: Reject stale approval on revision drift
- **GIVEN** Pending approval APR-001 expects revision 1 on protected node S001, but S001 advances to revision 2
- **WHEN** A human attempts to approve APR-001
- **THEN** Execution fails with `REVISION_CONFLICT` and S001 is not overwritten

#### Scenario: Prevent replay of already executed approval
- **GIVEN** Approval APR-001 has already been approved and applied
- **WHEN** A second approve call is issued for APR-001
- **THEN** ApprovalService rejects the call because status is no longer `pending`

## Assumptions

- Human reviewers inspect approvals via `/approvals` or `spec approvals`.

## Out Of Scope

- Multi-user RBAC / OAuth identity federation in local-first single-developer mode.

## Code Bindings

- `B004` → `groundcontrol.services.approvals.ApprovalService.approve` in `src/groundcontrol/services/approvals.py` (`resolved`)
- `B099` → `groundcontrol.dashboard.components.diff_viewer.render_approval_diff` in `src/groundcontrol/dashboard/components/diff_viewer.py` (`resolved`)
- `B102` → `groundcontrol.dashboard.pages.approvals.register_approvals_pages` in `src/groundcontrol/dashboard/pages/approvals.py` (`resolved`)
- `B162` → `groundcontrol.services.approvals.ApprovalError` in `src/groundcontrol/services/approvals.py` (`resolved`)
- `B163` → `groundcontrol.services.approvals.ApprovalService` in `src/groundcontrol/services/approvals.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Frontend renders approval notifications and Before/After diffs)

## Backlinks (Referenced By)

- [DOM002 — Governance & Human-in-the-Loop Approvals](../entities/dom002-governance-human-in-the-loop-approvals.md) (`parent_of`)
- [S006 — Generalized Multi-Category Human-in-the-Loop Approvals](../entities/s006-generalized-multi-category-human-in-the-loop-approvals.md) (`refines`)
- [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md) (`depends_on`)
- [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (`depends_on`)
- [S022 — Agent Friction Notes and Frontend Improvement Notifications](../entities/s022-agent-friction-notes-and-frontend-improvement-notifications.md) (`depends_on`)
- [THM005 — Protected Specification HITL Gate & Revision Conflict Theorem](../concepts/thm005-protected-specification-hitl-gate-revision-conflict-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
