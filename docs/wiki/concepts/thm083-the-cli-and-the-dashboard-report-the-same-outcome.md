---
id: THM083
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM083 — The CLI and the dashboard report the same outcome

The CLI and the dashboard report the same outcome

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Uniformity.adapters_report_same_outcome
- **Module:** GroundControl.Uniformity
- **Path:** formal/GroundControl/Uniformity.lean
- **Statement:** Exit code and notification type agree on success and pending approval, exit codes identify outcomes, and a failure is never reported as either.

## Outgoing Relations

- `formalizes` → [S065 — One outcome table for the CLI and the dashboard](../entities/s065-one-outcome-table-for-the-cli-and-the-dashboard.md)
- `depends_on` → [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md)

## Backlinks (Referenced By)

- [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
