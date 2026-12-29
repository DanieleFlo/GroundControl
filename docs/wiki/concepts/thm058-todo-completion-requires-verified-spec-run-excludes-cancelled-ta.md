---
id: THM058
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# THM058 — Todo completion requires verified spec run, excludes cancelled tasks, and tracks failure

Todo completion requires verified spec run, excludes cancelled tasks, and tracks failure

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Todos.completion_and_failure_invariants
- **Module:** GroundControl.Todos
- **Path:** formal/GroundControl/Todos.lean
- **Statement:** Proves a Todo is failed iff it contains a failed task, completed only when verified is true with at least one done task and every task done or cancelled, and never completed when verified is false.

## Outgoing Relations

- `formalizes` → [S044 — Multimedia Todos, plan publication and agent retrieval](../entities/s044-multimedia-todos-plan-publication-and-agent-retrieval.md)
- `depends_on` → [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md)

## Backlinks (Referenced By)

- [FM006 — GroundControl.Governance Formal Model](../entities/fm006-groundcontrol-governance-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
