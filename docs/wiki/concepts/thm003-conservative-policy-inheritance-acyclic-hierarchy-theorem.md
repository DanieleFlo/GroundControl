---
id: THM003
kind: theorem
category: concepts
scope: groundcontrol.formal.s003
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 2ced834c1458
---

# THM003 — Conservative Policy Inheritance & Acyclic Hierarchy Theorem

Conservative Policy Inheritance & Acyclic Hierarchy Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s003` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Graph.policy_inheritance_never_weakens
- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean
- **Statement:** theorem policy_inheritance_never_weakens + acyclic_parent_irreflexive

## Outgoing Relations

- `depends_on` → [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (Proven inside GroundControl.Graph)
- `formalizes` → [S003 — Acyclic Specification Hierarchy and Conservative Policy Inheritance](../concepts/s003-acyclic-specification-hierarchy-and-conservative-policy-inherita.md) (Kernel-checked Lean 4 theorem formalizing S003)
- `formalizes` → [S033 — Keep dashboard connections responsive during slow overview reads](../entities/s033-keep-dashboard-connections-responsive-during-slow-overview-reads.md)

## Backlinks (Referenced By)

- [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
