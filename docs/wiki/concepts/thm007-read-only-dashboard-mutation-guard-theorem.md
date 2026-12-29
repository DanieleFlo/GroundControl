---
id: THM007
kind: theorem
category: concepts
scope: groundcontrol.formal.s007
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# THM007 — Read-Only Dashboard Mutation Guard Theorem

Read-Only Dashboard Mutation Guard Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s007` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Frontend.readonly_dashboard_forbids_mutations
- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean
- **Statement:** theorem readonly_dashboard_forbids_mutations : permitDashboardAction true .mutateState = false /\ permitDashboardAction true .readView = true

## Outgoing Relations

- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (Proven inside GroundControl.Frontend)
- `formalizes` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Kernel-checked Lean 4 theorem formalizing S007)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
