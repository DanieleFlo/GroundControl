---
id: THM079
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM079 — A skill write leaves all other skills unchanged

A skill write leaves all other skills unchanged

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Cli.skill_write_preserves_other_skills
- **Module:** GroundControl.Cli
- **Path:** formal/GroundControl/Cli.lean
- **Statement:** Every write, accepted or rejected, leaves every other skill unchanged, including the copy with the same name in the other destination.

## Outgoing Relations

- `formalizes` → [S063 — Skill library management from the dashboard](../entities/s063-skill-library-management-from-the-dashboard.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)

## Backlinks (Referenced By)

- [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
