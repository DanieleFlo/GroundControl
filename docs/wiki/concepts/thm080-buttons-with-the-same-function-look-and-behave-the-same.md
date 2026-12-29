---
id: THM080
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# THM080 — Buttons with the same function look and behave the same

Buttons with the same function look and behave the same

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Uniformity.same_function_same_presentation
- **Module:** GroundControl.Uniformity
- **Path:** formal/GroundControl/Uniformity.lean
- **Statement:** When every button passes the conformance check, two buttons with the same function have the same style, icon and state on any two pages, and in read-only mode a button is enabled exactly when it only reads.

## Outgoing Relations

- `formalizes` → [S064 — One catalog, style and behavior for dashboard actions](../entities/s064-one-catalog-style-and-behavior-for-dashboard-actions.md)
- `depends_on` → [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md)

## Backlinks (Referenced By)

- [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
