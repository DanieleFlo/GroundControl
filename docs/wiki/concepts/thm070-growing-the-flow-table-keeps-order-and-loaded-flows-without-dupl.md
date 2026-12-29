---
id: THM070
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# THM070 — Growing the flow table keeps order and loaded flows without duplicates

Growing the flow table keeps order and loaded flows without duplicates

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Flows.flow_table_growth_sound
- **Module:** GroundControl.Flows
- **Path:** formal/GroundControl/Flows.lean
- **Statement:** Growing the table by one batch keeps priority order, never duplicates a flow, keeps every loaded flow that still exists, and adds at most one batch of new flows.

## Outgoing Relations

- `formalizes` → [S054 — Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance](../entities/s054-project-flows-multi-scale-diagrams-live-sync-drift-versioning-an.md)
- `depends_on` → [FM009 — GroundControl.Flows Formal Model](../entities/fm009-groundcontrol-flows-formal-model.md)

## Backlinks (Referenced By)

- [FM009 — GroundControl.Flows Formal Model](../entities/fm009-groundcontrol-flows-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
