---
id: THM065
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# THM065 — Before and Now views recover exactly the two compared flow versions

Before and Now views recover exactly the two compared flow versions

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Flows.comparison_recovers_both_versions
- **Module:** GroundControl.Flows
- **Path:** formal/GroundControl/Flows.lean
- **Statement:** Proves the merged comparison graph is lossless: filtering out now-only entries yields exactly the elements of the earlier version, and filtering out before-only entries yields exactly the elements of the later version.

## Outgoing Relations

- `formalizes` → [S054 — Project Flows: Multi-Scale Diagrams, Live Sync Drift, Versioning, and HITL Governance](../entities/s054-project-flows-multi-scale-diagrams-live-sync-drift-versioning-an.md)

## Backlinks (Referenced By)

- [FM009 — GroundControl.Flows Formal Model](../entities/fm009-groundcontrol-flows-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
