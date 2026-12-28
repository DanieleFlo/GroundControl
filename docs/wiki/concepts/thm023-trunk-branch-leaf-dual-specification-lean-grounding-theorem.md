---
id: THM023
kind: theorem
category: concepts
scope: groundcontrol.formal.s023
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: c6ff583f01de
---

# THM023 — Trunk-Branch-Leaf Dual Specification & Lean Grounding Theorem

Trunk-Branch-Leaf Dual Specification & Lean Grounding Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s023` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Graph.trunk_branch_leaf_grounding_sound
- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean
- **Statement:** theorem trunk_branch_leaf_grounding_sound : code-bound leaves ground branches upward and Lean usage chains ground foundational models

## Outgoing Relations

- `depends_on` → [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (Proven inside GroundControl.Graph)
- `formalizes` → [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (Kernel-checked Lean 4 theorem formalizing S023)

## Backlinks (Referenced By)

- [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
