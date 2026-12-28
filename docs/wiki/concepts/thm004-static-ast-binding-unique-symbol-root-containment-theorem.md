---
id: THM004
kind: theorem
category: concepts
scope: groundcontrol.formal.s004
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# THM004 — Static AST Binding Unique Symbol & Root Containment Theorem

Static AST Binding Unique Symbol & Root Containment Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s004` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Graph.binding_resolution_requires_unique_symbol_and_root
- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean
- **Statement:** theorem binding_resolution_requires_unique_symbol_and_root : resolveStaticBinding withinRoot matchCount = .resolved <-> withinRoot = true /\ matchCount = 1

## Outgoing Relations

- `depends_on` → [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (Proven inside GroundControl.Graph)
- `formalizes` → [S004 — Static Python AST Binding and Safe Source Preview](../entities/s004-static-python-ast-binding-and-safe-source-preview.md) (Kernel-checked Lean 4 theorem formalizing S004)

## Backlinks (Referenced By)

- [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
