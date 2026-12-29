---
id: THM074
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM074 — An audit reminder is due exactly when a limit is reached and it is not postponed

An audit reminder is due exactly when a limit is reached and it is not postponed

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Audits.due_iff_limit_reached_and_not_postponed
- **Module:** GroundControl.Audits
- **Path:** formal/GroundControl/Audits.lean
- **Statement:** A reminder is due if and only if its elapsed time or points reach a configured limit and any postponement has ended.

## Outgoing Relations

- `formalizes` → [S061 — Audit reminders by time and weighted changes](../entities/s061-audit-reminders-by-time-and-weighted-changes.md)
- `depends_on` → [FM010 — GroundControl.Audits Formal Model](../entities/fm010-groundcontrol-audits-formal-model.md)

## Backlinks (Referenced By)

- [FM010 — GroundControl.Audits Formal Model](../entities/fm010-groundcontrol-audits-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
