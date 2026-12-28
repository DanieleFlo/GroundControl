---
id: THM014
kind: theorem
category: concepts
scope: groundcontrol.formal.s014
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# THM014 — Separate Model Proof vs Code Conformance Guarantee Matrix Theorem

Separate Model Proof vs Code Conformance Guarantee Matrix Theorem

- **Kind:** `theorem` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.formal.s014` | **Effective Policy:** `approval_required` (from `DOM001`)

## Details

### Assumptions

- Standard Lean 4 core axioms only (zero sorry, zero custom axioms)

- **Lean Theorem:** GroundControl.Graph.model_proof_and_conformance_independent
- **Module:** GroundControl.Graph
- **Path:** formal/GroundControl/Graph.lean
- **Statement:** theorem model_proof_and_conformance_independent : exists GuaranteeMatrix with modelProofPassed = true /\ codeConformancePassed = false

## Outgoing Relations

- `depends_on` → [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (Proven inside GroundControl.Graph)
- `formalizes` → [S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix](../entities/s014-lean-4-formalization-alignment-and-separate-guarantee-matrix.md) (Kernel-checked Lean 4 theorem formalizing S014)

## Backlinks (Referenced By)

- [FM002 — GroundControl.Graph Formal Model](../entities/fm002-groundcontrol-graph-formal-model.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
