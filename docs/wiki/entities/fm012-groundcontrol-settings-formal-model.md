---
id: FM012
kind: formal_model
category: entities
scope: global
revision: 1
status: active
effective_policy: mutable
policy_source: DOM003
---

# FM012 — GroundControl.Settings Formal Model

GroundControl.Settings Formal Model

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `mutable` (from `DOM003`)

## Details

- **Module:** GroundControl.Settings
- **Path:** formal/GroundControl/Settings.lean
- **Statement:** Settings pages, the settings on each, and the changes that the dashboard accepts.

## Outgoing Relations

- `formalizes` → [S072 — Settings area with its own menu and one page per area](../entities/s072-settings-area-with-its-own-menu-and-one-page-per-area.md)
- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md)
- `parent_of` → [THM093 — Every setting is on exactly one page](../concepts/thm093-every-setting-is-on-exactly-one-page.md)
- `parent_of` → [THM094 — Setting changes respect the project](../concepts/thm094-setting-changes-respect-the-project.md)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM093 — Every setting is on exactly one page](../concepts/thm093-every-setting-is-on-exactly-one-page.md) (`depends_on`)
- [THM094 — Setting changes respect the project](../concepts/thm094-setting-changes-respect-the-project.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
