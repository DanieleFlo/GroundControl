---
id: DEC002
kind: decision
category: comparisons
scope: groundcontrol.formal
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3db7ac0ccd86
---

# DEC002 — No Automatic Python-to-Lean Transpiler

Co-design concrete Lean 4 formal models alongside specifications without attempting automatic Python-to-Lean transpilation.

- **Kind:** `decision` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.formal` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Co-design concrete Lean 4 formal models alongside specifications without attempting automatic Python-to-Lean transpilation.

- **Context:** General-purpose Python code uses dynamic libraries, I/O, and frameworks that cannot be faithfully transpiled to Lean 4 without losing soundness or maintainability.
- **Decision:** Maintain explicit Lean 4 formal models and sorry-free theorems in formal/ linked via formalizes edges, while verifying Python implementation conformance separately through differential and exhaustive tests.

## Consequences

- Lean 4 proves abstract domain invariants cleanly and reproducibly via lake build.
- Model Proof and Implementation Conformance are reported as separate, honest guarantee dimensions (S014).

## Alternatives

- Build an automatic Python AST to Lean 4 transpiler
- Skip formal verification altogether
## Outgoing Relations

- `applies_to` → [S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix](../entities/s014-lean-4-formalization-alignment-and-separate-guarantee-matrix.md) (Direct Lean 4 modeling without automatic Python transpiler)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
