---
id: S022
kind: contract
category: entities
scope: groundcontrol.governance.feedback
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM002
snapshot: c6ff583f01de
---

# S022 — Agent Friction Notes and Frontend Improvement Notifications

Enable AI agents to submit real DX friction notes and improvement proposals to the frontend Notification Center and HITL Approvals queue, automatically materializing an ungrounded leaf spec when approved with `implement`.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.governance.feedback` | **Effective Policy:** `approval_required` (from `DOM002`)

## Purpose

Enable AI agents to submit real DX friction notes and improvement proposals to the frontend Notification Center and HITL Approvals queue, automatically materializing an ungrounded leaf spec when approved with `implement`.


## Inputs

- title: str
- problem: str
- proposal: str
- category: str
- request_approval: bool

## Outputs

- Persisted NotificationEvent (`agent_suggestion`), chronological `docs/log.md` entry, and optional ApprovalRequest (`agent_decision_request`)

## Preconditions

- Project is initialized under `.spec/`.

## Postconditions

- Every `spec suggest` reaches the frontend via notification drawer or approval queue.
- Approving an `agent_decision_request` with `selected_option == 'implement'` creates a new active ungrounded leaf spec, immediately lowering Spec->Code Grounding below 100% until implemented and bound.

## Errors

- Validation error on empty title/problem/proposal

## Requirements

### Requirement: REQ-01 (`event_driven`)

When an agent runs `spec suggest`, the system SHALL emit a persistent `NotificationEvent(kind='agent_suggestion')` and append an entry to `docs/log.md`.

### Requirement: REQ-02 (`optional`)

Where `--request-approval` is set, the system SHALL also create an `ApprovalRequest(category='agent_decision_request')` with actionable options (`implement`, `backlog`, `dismiss`).

### Requirement: REQ-03 (`event_driven`)

When a human approves an `agent_decision_request` selecting `implement`, the Service Layer SHALL automatically materialize a new active leaf `SpecNode` with 0 bindings so coverage visibly drops (E502) until implemented.

## Scenarios

#### Scenario: Approve suggestion with implement drops spec grounding
- **GIVEN** Workspace has 100% Spec->Code Grounding and an agent submits a suggestion with `--request-approval`
- **WHEN** The user approves the request with option `implement`
- **THEN** A new active `SpecNode` is created with 0 bindings and `spec coverage` immediately reports it under `ungrounded_specs`

## Assumptions

- Suggestions remain open at all times so agents continuously surface real repository friction.

## Out Of Scope

- Auto-implementing code without human approval.

## Code Bindings

- `B184` → `groundcontrol.cli.app.suggest` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B185` → `groundcontrol.services.approvals.ApprovalService.submit_suggestion` in `src/groundcontrol/services/approvals.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md) (Uses frontend notification and approval delivery channel)
- `refines` → [S006 — Generalized Multi-Category Human-in-the-Loop Approvals](../entities/s006-generalized-multi-category-human-in-the-loop-approvals.md) (Leverages generalized agent_decision_request approval category)
- `depends_on` → [S011 — Karpathy LLM Wiki Hierarchical Documentation Architecture](../entities/s011-karpathy-llm-wiki-hierarchical-documentation-architecture.md) (Logs improvement suggestions in docs/log.md)

## Backlinks (Referenced By)

- [DOM002 — Governance & Human-in-the-Loop Approvals](../entities/dom002-governance-human-in-the-loop-approvals.md) (`parent_of`)
- [THM022 — Agent Suggestion Guaranteed Frontend Delivery Theorem](../concepts/thm022-agent-suggestion-guaranteed-frontend-delivery-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
