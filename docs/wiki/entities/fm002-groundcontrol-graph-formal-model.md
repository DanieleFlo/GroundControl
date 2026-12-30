---
id: FM002
kind: formal_model
category: entities
scope: groundcontrol.graph
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# FM002 — GroundControl.Graph Formal Model

Formalizes specification hierarchy acyclicity, conservative policy inheritance, static AST binding uniqueness, Lean/conformance separation, and Trunk-Branch-Leaf grounding.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.graph` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md) (GroundControl.Graph imports FM001)
- `parent_of` → [THM003 — Conservative Policy Inheritance & Acyclic Hierarchy Theorem](../concepts/thm003-conservative-policy-inheritance-acyclic-hierarchy-theorem.md)
- `parent_of` → [THM004 — Static AST Binding Unique Symbol & Root Containment Theorem](../concepts/thm004-static-ast-binding-unique-symbol-root-containment-theorem.md)
- `parent_of` → [THM014 — Separate Model Proof vs Code Conformance Guarantee Matrix Theorem](../concepts/thm014-separate-model-proof-vs-code-conformance-guarantee-matrix-theore.md)
- `parent_of` → [THM023 — Trunk-Branch-Leaf Dual Specification & Lean Grounding Theorem](../concepts/thm023-trunk-branch-leaf-dual-specification-lean-grounding-theorem.md)
- `parent_of` → [THM026 — Transparent Code Exclusions & Protected .spec/ Boundary Theorem](../concepts/thm026-transparent-code-exclusions-protected-spec-boundary-theorem.md)
- `parent_of` → [THM043 — Multi-language binding lock invalidation and opt-in coverage soundness](../concepts/thm043-multi-language-binding-lock-invalidation-and-opt-in-coverage-sou.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM003 — Conservative Policy Inheritance & Acyclic Hierarchy Theorem](../concepts/thm003-conservative-policy-inheritance-acyclic-hierarchy-theorem.md) (`depends_on`)
- [THM004 — Static AST Binding Unique Symbol & Root Containment Theorem](../concepts/thm004-static-ast-binding-unique-symbol-root-containment-theorem.md) (`depends_on`)
- [THM014 — Separate Model Proof vs Code Conformance Guarantee Matrix Theorem](../concepts/thm014-separate-model-proof-vs-code-conformance-guarantee-matrix-theore.md) (`depends_on`)
- [THM023 — Trunk-Branch-Leaf Dual Specification & Lean Grounding Theorem](../concepts/thm023-trunk-branch-leaf-dual-specification-lean-grounding-theorem.md) (`depends_on`)
- [THM026 — Transparent Code Exclusions & Protected .spec/ Boundary Theorem](../concepts/thm026-transparent-code-exclusions-protected-spec-boundary-theorem.md) (`depends_on`)
- [THM088 — Removing an edge keeps protection unless it is approved](../concepts/thm088-removing-an-edge-keeps-protection-unless-it-is-approved.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
