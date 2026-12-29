---
id: THM026
kind: theorem
category: concepts
scope: groundcontrol.formal.graph
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# THM026 — Transparent Code Exclusions & Protected .spec/ Boundary Theorem

Proves that disabled exclusion rules never match, authoritative `.spec/` metadata can never be excluded, and required + excluded symbols always sum exactly to all discovered symbols.

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.graph` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Lean Theorem:** GroundControl.Graph.exclusions_transparent_and_bounded
- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean
- **Statement:** theorem exclusions_transparent_and_bounded (e : ExclusionEval) (discovered : List Bool) : (e.ruleEnabled = false -> exclusionApplies e = false) /\ (e.targetsSpecMeta = true -> exclusionApplies e = false) /\ (partitionDiscoveredSymbols discovered).1 + (partitionDiscoveredSymbols discovered).2 = discovered.length

## Outgoing Relations

- `depends_on` → [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (Defined in GroundControl.Graph)
- `formalizes` → [S026 — File, Symbol, and Inline Code Exclusion Rules & Dedicated Management Page](../entities/s026-file-symbol-and-inline-code-exclusion-rules-dedicated-management.md) (Kernel-checked Lean 4 theorem formalizing S026)

## Backlinks (Referenced By)

- [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
