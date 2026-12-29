---
id: THM062
kind: theorem
category: concepts
scope: groundcontrol.formal.s054
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM062 — Project Flows, favorites, and flow prompts leave computeSnapshot invariant

Project Flows, favorites, and flow prompts leave computeSnapshot invariant

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s054` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Flows.flow_and_preferences_snapshot_invariant
- **Module:** GroundControl.Flows
- **Path:** formal/GroundControl/Flows.lean
- **Statement:** Proves mutating flows, favorite IDs, or flow prompt templates preserves the authoritative workspace snapshot digest.

## Outgoing Relations

- `formalizes` → [S054 — Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance](../entities/s054-project-flows-multi-scale-diagrams-live-sync-drift-versioning-an.md)

## Backlinks (Referenced By)

- [FM009 — GroundControl.Flows Formal Model](../entities/fm009-groundcontrol-flows-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
