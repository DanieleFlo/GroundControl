---
id: THM094
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: mutable
policy_source: DOM003
---

# THM094 — Setting changes respect the project

Setting changes respect the project

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `mutable` (from `DOM003`)

## Details

- **Lean Theorem:** GroundControl.Settings.changes_respect_the_project
- **Module:** GroundControl.Settings
- **Path:** formal/GroundControl/Settings.lean
- **Statement:** Over any sequence of changes, personal changes and a read-only dashboard leave the project configuration unchanged, and without a confirmation no protection becomes weaker.

## Outgoing Relations

- `formalizes` → [S072 — Settings area with its own menu and one page per area](../entities/s072-settings-area-with-its-own-menu-and-one-page-per-area.md)
- `depends_on` → [FM012 — GroundControl.Settings Formal Model](../entities/fm012-groundcontrol-settings-formal-model.md)

## Backlinks (Referenced By)

- [FM012 — GroundControl.Settings Formal Model](../entities/fm012-groundcontrol-settings-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
