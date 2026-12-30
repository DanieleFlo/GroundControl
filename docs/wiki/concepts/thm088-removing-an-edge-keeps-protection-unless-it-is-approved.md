---
id: THM088
kind: theorem
category: concepts
scope: global
revision: 1
status: active
effective_policy: mutable
policy_source: project.default
---

# THM088 — Removing an edge keeps protection unless it is approved

Removing an edge keeps protection unless it is approved

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `-` | **Effective Policy:** `mutable` (from `project.default`)

## Details

- **Lean Theorem:** GroundControl.Graph.edge_removal_keeps_protection
- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean
- **Statement:** Without approval an edge is removed exactly when the effective policy keeps its rank

## Outgoing Relations

- `formalizes` → [S069 — Gate the removal of a parent_of edge below a protected specification](../entities/s069-gate-the-removal-of-a-parent-of-edge-below-a-protected-specifica.md)
- `depends_on` → [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
