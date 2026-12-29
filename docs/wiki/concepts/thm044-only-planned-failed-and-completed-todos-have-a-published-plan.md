---
id: THM044
kind: theorem
category: concepts
scope: global
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# THM044 — Only planned, failed, and completed Todos have a published plan

Only planned, failed, and completed Todos have a published plan

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `2`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Todos.published_iff_planned_or_completed
- **Module:** GroundControl.Todos
- **Path:** formal/GroundControl/Todos.lean
- **Statement:** In every reachable state, a validated plan exists exactly for planned, failed, and completed Todos.

## Outgoing Relations

- `formalizes` → [S044 — Multimedia Todos, plan publication and agent retrieval](../entities/s044-multimedia-todos-plan-publication-and-agent-retrieval.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
