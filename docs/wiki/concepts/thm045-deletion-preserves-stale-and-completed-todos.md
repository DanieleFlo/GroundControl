---
id: THM045
kind: theorem
category: concepts
scope: global
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM045 — Deletion preserves stale and completed Todos

Deletion preserves stale and completed Todos

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `2`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Todos.deletion_guard
- **Module:** GroundControl.Todos
- **Path:** formal/GroundControl/Todos.lean
- **Statement:** Only a matching revision of a new, planned, or failed Todo can be deleted. A rejected request leaves its state intact.

## Outgoing Relations

- `formalizes` → [S044 — Multimedia Todos, plan publication and agent retrieval](../entities/s044-multimedia-todos-plan-publication-and-agent-retrieval.md)
- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
