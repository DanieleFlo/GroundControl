---
id: FM006
kind: formal_model
category: entities
scope: groundcontrol.governance
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# FM006 — GroundControl.Governance Formal Model

Formalizes HITL approval gates, multi-category revision freshness, non-bypassable workflow state machine transitions, and agent DX suggestion delivery.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.governance` | **Effective Policy:** `approval_required` (from `DOM001`)

**Chapters**

- L23-26 ~24 tok Details — Module: GroundControl.Governance

## Details

- **Module:** GroundControl.Governance
- **Path:** formal/GroundControl/Governance.lean

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md) (GroundControl.Governance imports FM001)
- `parent_of` → [THM005 — Protected Specification HITL Gate & Revision Conflict Theorem](../concepts/thm005-protected-specification-hitl-gate-revision-conflict-theorem.md)
- `parent_of` → [THM006 — Multi-Category Uniform HITL Freshness Gate Theorem](../concepts/thm006-multi-category-uniform-hitl-freshness-gate-theorem.md)
- `parent_of` → [THM013 — Non-Bypassable Workflow State Machine Gates Theorem](../concepts/thm013-non-bypassable-workflow-state-machine-gates-theorem.md)
- `parent_of` → [THM022 — Agent Suggestion Guaranteed Frontend Delivery Theorem](../concepts/thm022-agent-suggestion-guaranteed-frontend-delivery-theorem.md)
- `parent_of` → [THM034 — Requirement checkpoints preserve existing workflow gates](../concepts/thm034-requirement-checkpoints-preserve-existing-workflow-gates.md)
- `parent_of` → [THM035 — Proposals require activation and ordinary gates](../concepts/thm035-proposals-require-activation-and-ordinary-gates.md)
- `parent_of` → [THM044 — Only planned, failed, and completed Todos have a published plan](../concepts/thm044-only-planned-failed-and-completed-todos-have-a-published-plan.md)
- `parent_of` → [THM050 — Browser red evidence requires a failed frontend scenario](../concepts/thm050-browser-red-evidence-requires-a-failed-frontend-scenario.md)
- `parent_of` → [THM058 — Todo completion requires verified spec run, excludes cancelled tasks, and tracks failure](../concepts/thm058-todo-completion-requires-verified-spec-run-excludes-cancelled-ta.md)
- `parent_of` → [THM064 — Auto-unblock Todo plan tasks on HITL approval](../concepts/thm064-auto-unblock-todo-plan-tasks-on-hitl-approval.md)
- `parent_of` → [THM069 — Blocked tasks resume whatever the order of block and approval](../concepts/thm069-blocked-tasks-resume-whatever-the-order-of-block-and-approval.md)
- `parent_of` → [THM071 — Todo priority is absent from the agent view](../concepts/thm071-todo-priority-is-absent-from-the-agent-view.md)
- `parent_of` → [THM072 — Todo page order and priority filter](../concepts/thm072-todo-page-order-and-priority-filter.md)
- `parent_of` → [THM084 — A commit requires every browser script to pass](../concepts/thm084-a-commit-requires-every-browser-script-to-pass.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM005 — Protected Specification HITL Gate & Revision Conflict Theorem](../concepts/thm005-protected-specification-hitl-gate-revision-conflict-theorem.md) (`depends_on`)
- [THM006 — Multi-Category Uniform HITL Freshness Gate Theorem](../concepts/thm006-multi-category-uniform-hitl-freshness-gate-theorem.md) (`depends_on`)
- [THM013 — Non-Bypassable Workflow State Machine Gates Theorem](../concepts/thm013-non-bypassable-workflow-state-machine-gates-theorem.md) (`depends_on`)
- [THM022 — Agent Suggestion Guaranteed Frontend Delivery Theorem](../concepts/thm022-agent-suggestion-guaranteed-frontend-delivery-theorem.md) (`depends_on`)
- [THM034 — Requirement checkpoints preserve existing workflow gates](../concepts/thm034-requirement-checkpoints-preserve-existing-workflow-gates.md) (`depends_on`)
- [THM044 — Only planned, failed, and completed Todos have a published plan](../concepts/thm044-only-planned-failed-and-completed-todos-have-a-published-plan.md) (`depends_on`)
- [THM050 — Browser red evidence requires a failed frontend scenario](../concepts/thm050-browser-red-evidence-requires-a-failed-frontend-scenario.md) (`depends_on`)
- [THM058 — Todo completion requires verified spec run, excludes cancelled tasks, and tracks failure](../concepts/thm058-todo-completion-requires-verified-spec-run-excludes-cancelled-ta.md) (`depends_on`)
- [THM064 — Auto-unblock Todo plan tasks on HITL approval](../concepts/thm064-auto-unblock-todo-plan-tasks-on-hitl-approval.md) (`depends_on`)
- [THM069 — Blocked tasks resume whatever the order of block and approval](../concepts/thm069-blocked-tasks-resume-whatever-the-order-of-block-and-approval.md) (`depends_on`)
- [THM071 — Todo priority is absent from the agent view](../concepts/thm071-todo-priority-is-absent-from-the-agent-view.md) (`depends_on`)
- [THM072 — Todo page order and priority filter](../concepts/thm072-todo-page-order-and-priority-filter.md) (`depends_on`)
- [THM084 — A commit requires every browser script to pass](../concepts/thm084-a-commit-requires-every-browser-script-to-pass.md) (`depends_on`)
- [THM092 — The review of a change shows every entry exactly once](../concepts/thm092-the-review-of-a-change-shows-every-entry-exactly-once.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
