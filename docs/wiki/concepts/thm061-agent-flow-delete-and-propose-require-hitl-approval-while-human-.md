---
id: THM061
kind: theorem
category: concepts
scope: groundcontrol.formal.s054
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM061 — Agent flow delete and propose require HITL approval while human delete executes directly

Agent flow delete and propose require HITL approval while human delete executes directly

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s054` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Flows.flow_governance_asymmetric_delete
- **Module:** GroundControl.Flows
- **Path:** formal/GroundControl/Flows.lean
- **Statement:** Proves agent deletes and proposals require approval, human deletes succeed directly when writable, and read-only mode blocks mutations.

## Outgoing Relations

- `formalizes` → [S054 — Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance](../entities/s054-project-flows-multi-scale-diagrams-live-sync-drift-versioning-an.md)

## Backlinks (Referenced By)

- [FM009 — GroundControl.Flows Formal Model](../entities/fm009-groundcontrol-flows-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
