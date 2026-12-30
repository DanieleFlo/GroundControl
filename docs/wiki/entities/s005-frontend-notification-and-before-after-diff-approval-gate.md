---
id: S005
kind: contract
category: entities
scope: groundcontrol.approvals
revision: 5
status: active
effective_policy: approval_required
policy_source: DOM002
---

# S005 — Frontend Notification and Before/After Diff Approval Gate

Gate modifications to protected (`approval_required` / `immutable`) specifications through frontend notifications with deterministic Before/After diffs and anti-stale revision checks.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `5`
- **Scope:** `groundcontrol.approvals` | **Effective Policy:** `approval_required` (from `DOM002`)


**Chapters**

- L46-51 ~20 tok Inputs — expected_revision: int
- L53-55 ~36 tok Outputs — Pending ApprovalRequest (APR-###) with structured Before/After diff and…
- L57-59 ~24 tok Preconditions — Target node exists and has effective policy approval_required or immutable.
- L61-65 ~99 tok Postconditions — Protected entities are never mutated directly without an approved fresh ticket.
- L67-70 ~32 tok Errors — REVISION_CONFLICT: target entity revision changed since proposal creation
- L74-76 ~50 tok Requirement: REQ-01 (`event_driven`) — When an agent proposes updating a protected entity, the system SHALL create a pending…
- L78-80 ~39 tok Requirement: REQ-02 (`ubiquitous`) — The approval UI MUST display deterministic Before/After field diffs visually separated…
- L82-84 ~50 tok Requirement: REQ-03 (`unwanted`) — If any target entity revision drifted before approval execution, then ApprovalService…
- L86-88 ~44 tok Requirement: REQ-04 (`event_driven`) — When a human selects Approve & Apply, Request Changes, or Reject, the system SHALL record…
- L90-92 ~93 tok Requirement: REQ-05 (`event_driven`) — When ApprovalService approves and applies a pending ApprovalRequest (APR-###), it SHALL…
- L94-96 ~56 tok Requirement: REQ-06 (`ubiquitous`) — The approval page SHALL present every request, whatever its operation, in one order: what…
- L98-100 ~71 tok Requirement: REQ-07 (`ubiquitous`) — The approval page SHALL list each difference as an added, edited or removed item, with…
- L102-104 ~40 tok Requirement: REQ-08 (`state_driven`) — While a request is pending, its decision buttons SHALL stay visible at every scroll…
- L106-108 ~59 tok Requirement: REQ-09 (`event_driven`) — When a decision is recorded, the page SHALL stay on that request, show the recorded…
- L110-112 ~40 tok Requirement: REQ-10 (`unwanted`) — If a rejection or a change request has no text, then ApprovalService SHALL refuse it, for…
- L114-116 ~41 tok Requirement: REQ-11 (`state_driven`) — While a request is stale, the page SHALL state at every visit which entity changed, with…
- L120-123 ~73 tok Scenario: Reject stale approval on revision drift — GIVEN Pending approval APR-001 expects revision 1 on protected node S001, but S001…
- L125-128 ~65 tok Scenario: Prevent replay of already executed approval — GIVEN Approval APR-001 has already been approved and applied
- L130-134 ~133 tok Scenario: Notify post-approval listeners only on approval — GIVEN A Todo PlanTask is blocked with approval_id APR-001 and a post-approval listener is…
- L136-140 ~78 tok Scenario: Stay on the decided request — GIVEN Two pending approvals and the reader at the end of the first
- L142-145 ~47 tok Scenario: Refuse an empty rejection — GIVEN A pending approval
- L147-149 ~22 tok Assumptions — Human reviewers inspect approvals via /approvals or spec approvals.
- L151-153 ~25 tok Out Of Scope — Multi-user RBAC / OAuth identity federation in local-first single-developer mode.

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
- Approving a pending ticket invokes registered post-approval listeners (such as auto-unblocking Todo plan tasks linked to that approval_id), whereas rejecting or requesting changes does not.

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

### Requirement: REQ-05 (`event_driven`)

When ApprovalService approves and applies a pending ApprovalRequest (APR-###), it SHALL notify registered post-approval listeners with the approved request so dependent domain services (such as TodoService auto-unblocking blocked PlanTasks) react automatically, while reject and request_changes SHALL NOT trigger approval listeners.

### Requirement: REQ-06 (`ubiquitous`)

The approval page SHALL present every request, whatever its operation, in one order: what is asked and what approval does, warnings, changes, agent rationale, impact, technical details.

### Requirement: REQ-07 (`ubiquitous`)

The approval page SHALL list each difference as an added, edited or removed item, with requirements and scenarios written as sentences. Every differing field MUST appear in that list, and serialized data MUST appear only under technical details.

### Requirement: REQ-08 (`state_driven`)

While a request is pending, its decision buttons SHALL stay visible at every scroll position, on desktop and on a phone.

### Requirement: REQ-09 (`event_driven`)

When a decision is recorded, the page SHALL stay on that request, show the recorded result and offer the next pending request. The address, the selected row and the shown request MUST always agree.

### Requirement: REQ-10 (`unwanted`)

If a rejection or a change request has no text, then ApprovalService SHALL refuse it, for the CLI and the dashboard alike.

### Requirement: REQ-11 (`state_driven`)

While a request is stale, the page SHALL state at every visit which entity changed, with its expected and current revision.

## Scenarios

#### Scenario: Reject stale approval on revision drift
- **GIVEN** Pending approval APR-001 expects revision 1 on protected node S001, but S001 advances to revision 2
- **WHEN** A human attempts to approve APR-001
- **THEN** Execution fails with `REVISION_CONFLICT` and S001 is not overwritten

#### Scenario: Prevent replay of already executed approval
- **GIVEN** Approval APR-001 has already been approved and applied
- **WHEN** A second approve call is issued for APR-001
- **THEN** ApprovalService rejects the call because status is no longer `pending`

#### Scenario: Notify post-approval listeners only on approval
- **GIVEN** A Todo PlanTask is blocked with approval_id APR-001 and a post-approval listener is registered on ApprovalService
- **WHEN** A human approves APR-001 via /approvals or CLI
- **THEN** ApprovalService executes the approved action and notifies listeners so the blocked task transitions automatically to in_progress with approval_id cleared
- **AND** Rejecting or requesting changes on APR-001 does not invoke post-approval listeners and leaves the task blocked.

#### Scenario: Stay on the decided request
- **GIVEN** Two pending approvals and the reader at the end of the first
- **WHEN** The reader approves the first
- **THEN** The page still shows the first with its recorded result, and a button opens the second
- **AND** A second click on the same spot decides nothing

#### Scenario: Refuse an empty rejection
- **GIVEN** A pending approval
- **WHEN** A human rejects it without a text
- **THEN** ApprovalService refuses the call and the approval stays pending

## Assumptions

- Human reviewers inspect approvals via `/approvals` or `spec approvals`.

## Out Of Scope

- Multi-user RBAC / OAuth identity federation in local-first single-developer mode.

## Code Bindings

- `B004` → `groundcontrol.services.approvals.ApprovalService.approve` in `src/groundcontrol/services/approvals.py` (`resolved`)
- `B102` → `groundcontrol.dashboard.pages.approvals.register_approvals_pages` in `src/groundcontrol/dashboard/pages/approvals.py` (`resolved`)
- `B162` → `groundcontrol.services.approvals.ApprovalError` in `src/groundcontrol/services/approvals.py` (`resolved`)
- `B163` → `groundcontrol.services.approvals.ApprovalService` in `src/groundcontrol/services/approvals.py` (`resolved`)
- `B461` → `groundcontrol.services.approval_review.ChangeKind` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B462` → `groundcontrol.services.approval_review.ReviewItem` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B463` → `groundcontrol.services.approval_review.ReviewEntry` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B464` → `groundcontrol.services.approval_review.ApprovalReview` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B465` → `groundcontrol.services.approval_review.is_obligation_field` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B466` → `groundcontrol.services.approval_review.field_title` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B467` → `groundcontrol.services.approval_review.summarize` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B468` → `groundcontrol.services.approval_review.review_entry` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B469` → `groundcontrol.services.approval_review.text_parts` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B470` → `groundcontrol.services.approval_review.stale_reasons` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B471` → `groundcontrol.services.approval_review.revision_prompt` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B472` → `groundcontrol.services.approval_review.revision_changes` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B473` → `groundcontrol.services.approval_review.review_request` in `src/groundcontrol/services/approval_review.py` (`resolved`)
- `B474` → `groundcontrol.dashboard.components.approval_changes.render_text` in `src/groundcontrol/dashboard/components/approval_changes.py` (`resolved`)
- `B475` → `groundcontrol.dashboard.components.approval_changes.render_entry` in `src/groundcontrol/dashboard/components/approval_changes.py` (`resolved`)
- `B476` → `groundcontrol.dashboard.components.approval_changes.closed_section` in `src/groundcontrol/dashboard/components/approval_changes.py` (`resolved`)
- `B477` → `groundcontrol.dashboard.components.approval_changes.render_changes` in `src/groundcontrol/dashboard/components/approval_changes.py` (`resolved`)
- `B478` → `groundcontrol.dashboard.components.approval_detail.status_words` in `src/groundcontrol/dashboard/components/approval_detail.py` (`resolved`)
- `B479` → `groundcontrol.dashboard.components.approval_detail.DetailActions` in `src/groundcontrol/dashboard/components/approval_detail.py` (`resolved`)
- `B480` → `groundcontrol.dashboard.components.approval_detail.render_approval_detail` in `src/groundcontrol/dashboard/components/approval_detail.py` (`resolved`)
- `B511` → `render_item` in `src/groundcontrol/dashboard/components/approval_changes.py` (`resolved`)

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
- [THM064 — Auto-unblock Todo plan tasks on HITL approval](../concepts/thm064-auto-unblock-todo-plan-tasks-on-hitl-approval.md) (`formalizes`)
- [THM092 — The review of a change shows every entry exactly once](../concepts/thm092-the-review-of-a-change-shows-every-entry-exactly-once.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
