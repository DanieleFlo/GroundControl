---
id: THM075
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# THM075 — More time or changes never make a due audit reminder not due

More time or changes never make a due audit reminder not due

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Audits.due_is_monotone
- **Module:** GroundControl.Audits
- **Path:** formal/GroundControl/Audits.lean
- **Statement:** Once due, a reminder stays due as time and the ledger total grow.

## Outgoing Relations

- `formalizes` → [S061 — Audit reminders by time and weighted changes](../entities/s061-audit-reminders-by-time-and-weighted-changes.md)
- `depends_on` → [FM010 — GroundControl.Audits Formal Model](../entities/fm010-groundcontrol-audits-formal-model.md)

## Backlinks (Referenced By)

- [FM010 — GroundControl.Audits Formal Model](../entities/fm010-groundcontrol-audits-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
