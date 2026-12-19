---
id: THM021
kind: theorem
category: concepts
scope: groundcontrol.formal.s021
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# THM021 — Persistent UI Preferences Snapshot Invariance Theorem

Persistent UI Preferences Snapshot Invariance Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s021` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Frontend.ui_preferences_snapshot_invariant
- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean
- **Statement:** theorem ui_preferences_snapshot_invariant : updateUiPrefs preserves authoritative workspace snapshot

## Outgoing Relations

- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (Proven inside GroundControl.Frontend)
- `formalizes` → [S021 — Persistent Frontend User Preferences Across Sessions](../entities/s021-persistent-frontend-user-preferences-across-sessions.md) (Kernel-checked Lean 4 theorem formalizing S021)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
