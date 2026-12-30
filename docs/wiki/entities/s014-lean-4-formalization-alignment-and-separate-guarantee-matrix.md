---
id: S014
kind: contract
category: entities
scope: groundcontrol.formal
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix

Track Lean 4 formal models and theorems as a Dual Formalization Tree grounded in specifications via `formalizes` and Lean dependency chains while strictly separating model proofs from code conformance.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.formal` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L32-34 ~31 tok Inputs — Lean 4 Lake project under formal/, formal_model and theorem IR nodes, and…
- L36-38 ~42 tok Outputs — Separate verification dimensions (lean_build, required_proofs, axiom_policy…
- L40-42 ~26 tok Preconditions — formal/lakefile.toml and Lean 4 toolchain are configured when require_lean = true.
- L44-47 ~52 tok Postconditions — Model proof status never implies Python code conformance status.
- L49-55 ~53 tok Errors — E301: Lean build failed
- L57-69 ~159 tok Requirements — GroundControl SHALL track Lean model proofs (lean_build, required_proofs, axiom_policy)…
- L71-76 ~89 tok Scenarios — GIVEN All Lean 4 proofs compile cleanly with zero sorry and zero custom axioms, while a…
- L78-80 ~27 tok Assumptions — Lean 4 proofs verify mathematical properties of the formal model under declared…
- L82-84 ~18 tok Out Of Scope — Automated transpilation of arbitrary Python into Lean 4.

## Inputs

- Lean 4 Lake project under `formal/`, `formal_model` and `theorem` IR nodes, and `formalizes`/`depends_on` edges

## Outputs

- Separate verification dimensions (`lean_build`, `required_proofs`, `axiom_policy`, `conformance`), Dual-Tree Grounding report, and live extracted Lean source

## Preconditions

- `formal/lakefile.toml` and Lean 4 toolchain are configured when `require_lean = true`.

## Postconditions

- Model proof status never implies Python code conformance status.
- Every active formal artifact is either spec-grounded or transitively used by a grounded formal artifact (no E503 islands).

## Errors

- E301: Lean build failed
- E302: Incomplete proof (`sorry`) or missing required theorem
- E303: Custom axiom violation
- E503: Ungrounded formal island
- E701: Missing Lake config when require_lean=true

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

GroundControl SHALL track Lean model proofs (`lean_build`, `required_proofs`, `axiom_policy`) independently from Python implementation conformance (`conformance`, `application_tests`).

### Requirement: REQ-02 (`ubiquitous`)

Every active `formal_model` or `theorem` MUST either formalize a grounded specification or be transitively imported/used by a formally grounded Lean artifact, or be flagged as E503.

### Requirement: REQ-03 (`unwanted`)

If any Lean file contains `sorry` or a custom `axiom`, then verification SHALL fail with E302/E303 without skipping application tests.

## Scenarios

#### Scenario: Keep model proof and code conformance independent
- **GIVEN** All Lean 4 proofs compile cleanly with zero sorry and zero custom axioms, while a Python conformance test fails
- **WHEN** `spec run` executes
- **THEN** `lean_build` and `required_proofs` report `passed`, `application_tests` reports `failed`, and overall run fails

## Assumptions

- Lean 4 proofs verify mathematical properties of the formal model under declared assumptions.

## Out Of Scope

- Automated transpilation of arbitrary Python into Lean 4.

## Code Bindings

- `B012` → `groundcontrol.services.compiler.SpecCompiler._check_lean` in `src/groundcontrol/services/compiler.py` (`resolved`)
- `B107` → `groundcontrol.dashboard.pages.lean.register_lean_pages` in `src/groundcontrol/dashboard/pages/lean.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md) (Lean checks execute inside the unified `spec run` pipeline)
- `parent_of` → [S068 — Report custom Lean axioms and ignore sorry in comments](../entities/s068-report-custom-lean-axioms-and-ignore-sorry-in-comments.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [DEC002 — No Automatic Python-to-Lean Transpiler](../comparisons/dec002-no-automatic-python-to-lean-transpiler.md) (`applies_to`)
- [S020 — Coverage Reporting, Fast Static Inspection, and Lean Formal Artifact CLI](../entities/s020-coverage-reporting-fast-static-inspection-and-lean-formal-artifa.md) (`depends_on`)
- [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (`constrains`)
- [THM014 — Separate Model Proof vs Code Conformance Guarantee Matrix Theorem](../concepts/thm014-separate-model-proof-vs-code-conformance-guarantee-matrix-theore.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
