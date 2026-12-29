---
id: THM076
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# THM076 — Resetting an audit reminder restarts only that reminder

Resetting an audit reminder restarts only that reminder

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Audits.reset_zeroes_only_its_target
- **Module:** GroundControl.Audits
- **Path:** formal/GroundControl/Audits.lean
- **Statement:** A reset gives the chosen reminder zero elapsed time and points and no postponement, and every other reminder is unchanged.

## Outgoing Relations

- `formalizes` → [S061 — Audit reminders by time and weighted changes](../entities/s061-audit-reminders-by-time-and-weighted-changes.md)
- `depends_on` → [FM010 — GroundControl.Audits Formal Model](../entities/fm010-groundcontrol-audits-formal-model.md)

## Backlinks (Referenced By)

- [FM010 — GroundControl.Audits Formal Model](../entities/fm010-groundcontrol-audits-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
