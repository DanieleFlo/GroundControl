---
id: THM056
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2ced834c1458
---

# THM056 — Continuous workflow history retains the loaded prefix

Continuous workflow history retains the loaded prefix

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Frontend.workflow_history_retains_prefix
- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean
- **Statement:** Appending a batch of unseen workflow IDs preserves the entire loaded prefix and adds at most 45 records.

## Outgoing Relations

- `formalizes` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md)
- `depends_on` → [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md)

## Backlinks (Referenced By)

- [FM007 — GroundControl.Frontend Formal Model](../entities/fm007-groundcontrol-frontend-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
