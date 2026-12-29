---
id: THM064
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM064 — Auto-unblock Todo plan tasks on HITL approval

Auto-unblock Todo plan tasks on HITL approval

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Todos.auto_unblock_on_approval_sound
- **Module:** GroundControl.Todos
- **Path:** formal/GroundControl/Todos.lean
- **Statement:** Approving APR-### transitions matching blocked PlanTasks to in_progress with approval_id cleared, is idempotent, and leaves rejected, changes-requested, non-blocked, and unrelated tasks untouched.

## Outgoing Relations

- `formalizes` → [S044 — Multimedia Todos, plan publication and agent retrieval](../entities/s044-multimedia-todos-plan-publication-and-agent-retrieval.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)
- `formalizes` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
