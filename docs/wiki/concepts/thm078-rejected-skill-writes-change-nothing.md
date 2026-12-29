---
id: THM078
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# THM078 — Rejected skill writes change nothing

Rejected skill writes change nothing

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Cli.rejected_skill_writes_change_nothing
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** Adding to an occupied key, or editing and deleting with an outdated digest, leaves the whole skill library unchanged.

## Outgoing Relations

- `formalizes` → [S063 — Skill library management from the dashboard](../entities/s063-skill-library-management-from-the-dashboard.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
