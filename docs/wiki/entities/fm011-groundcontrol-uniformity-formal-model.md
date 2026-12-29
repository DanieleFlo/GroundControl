---
id: FM011
kind: formal_model
category: entities
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# FM011 — GroundControl.Uniformity Formal Model

GroundControl.Uniformity Formal Model

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Uniformity
- **Path:** formal/GroundControl/Uniformity.lean
- **Statement:** Action catalog, legacy counts and outcome table shared by every page and command.

## Outgoing Relations

- `formalizes` → [S064 — One catalog, style and behavior for dashboard actions](../entities/s064-one-catalog-style-and-behavior-for-dashboard-actions.md)
- `formalizes` → [S065 — One outcome table for the CLI and the dashboard](../entities/s065-one-outcome-table-for-the-cli-and-the-dashboard.md)
- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md)
- `depends_on` → [FM008 — GroundControl.Cli Formal Model](../entities/fm008-groundcontrol-cli-formal-model.md)
- `parent_of` → [THM080 — Buttons with the same function look and behave the same](../concepts/thm080-buttons-with-the-same-function-look-and-behave-the-same.md)
- `parent_of` → [THM081 — An icon identifies one action](../concepts/thm081-an-icon-identifies-one-action.md)
- `parent_of` → [THM082 — Legacy buttons never increase](../concepts/thm082-legacy-buttons-never-increase.md)
- `parent_of` → [THM083 — The CLI and the dashboard report the same outcome](../concepts/thm083-the-cli-and-the-dashboard-report-the-same-outcome.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM080 — Buttons with the same function look and behave the same](../concepts/thm080-buttons-with-the-same-function-look-and-behave-the-same.md) (`depends_on`)
- [THM081 — An icon identifies one action](../concepts/thm081-an-icon-identifies-one-action.md) (`depends_on`)
- [THM082 — Legacy buttons never increase](../concepts/thm082-legacy-buttons-never-increase.md) (`depends_on`)
- [THM083 — The CLI and the dashboard report the same outcome](../concepts/thm083-the-cli-and-the-dashboard-report-the-same-outcome.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
