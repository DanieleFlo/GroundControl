---
id: THM066
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM066 — Every flow is listed in exactly one of the favorites strip and the flow table

Every flow is listed in exactly one of the favorites strip and the flow table

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Flows.favorites_split_disjoint_complete
- **Module:** GroundControl.Flows
- **Path:** formal/GroundControl/Flows.lean
- **Statement:** Proves the favorites strip and the scrollable table are disjoint and together contain every Project Flow.

## Outgoing Relations

- `formalizes` → [S054 — Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance](../entities/s054-project-flows-multi-scale-diagrams-live-sync-drift-versioning-an.md)

## Backlinks (Referenced By)

- [FM009 — GroundControl.Flows Formal Model](../entities/fm009-groundcontrol-flows-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
