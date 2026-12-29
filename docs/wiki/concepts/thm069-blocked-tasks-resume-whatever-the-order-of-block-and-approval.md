---
id: THM069
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# THM069 — Blocked tasks resume whatever the order of block and approval

Blocked tasks resume whatever the order of block and approval

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Todos.approval_release_order_independent
- **Module:** GroundControl.Todos
- **Path:** formal/GroundControl/Todos.lean
- **Statement:** Saving a task blocked on an approved request yields in_progress with approval_id cleared, exactly as approving after blocking does; a request that is unknown or not approved leaves the task blocked, and tasks without an approval ID are unchanged.

## Outgoing Relations

- `formalizes` → [S044 — Multimedia Todos, plan publication and agent retrieval](../entities/s044-multimedia-todos-plan-publication-and-agent-retrieval.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
