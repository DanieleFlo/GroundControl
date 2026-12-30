---
id: S023
kind: invariant
category: concepts
scope: groundcontrol.graph.grounding
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts

Enforce the Trunk-Branch-Leaf Grounding Invariant across both the Specification hierarchy and the Dual Lean 4 Formalization tree so no active spec or formal artifact floats disconnected from code.

- **Kind:** `invariant` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.graph.grounding` | **Effective Policy:** `approval_required` (from `DOM001`)

- **Property:** Every active spec either has >= 1 resolved code binding (leaf) or reaches a leaf via directed grounding edges (trunk/branch); every active Lean artifact either formalizes a grounded spec (spec_grounded) or is transitively used by a grounded Lean artifact (supporting).
- **Domain:** groundcontrol.services.graph

**Chapters**

- L29-41 ~158 tok Requirements — Every active specification without direct code bindings MUST transitively reach at least…
- L43-48 ~76 tok Scenarios — GIVEN An active spec S999 has no code bindings and no downward path to a leaf, and active…
- L50-52 ~35 tok Assumptions — Grounding roles are classified as trunk|branch|leaf|ungrounded (specs) and…
- L54-56 ~23 tok Out Of Scope — Requiring 1-to-1 symbol bindings on high-level domain/trunk specifications.

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Every active specification without direct code bindings MUST transitively reach at least one code-bound leaf specification or be flagged as E502 (`ungrounded`).

### Requirement: REQ-02 (`ubiquitous`)

Every active Lean 4 `formal_model` or `theorem` MUST either formalize/verify a grounded specification or be transitively used by a formally grounded Lean artifact, or be flagged as E503 (`ungrounded`).

### Requirement: REQ-03 (`state_driven`)

While a specification or formal artifact is in `draft` status, it MAY remain temporarily ungrounded with an advisory warning only.

## Scenarios

#### Scenario: Detect floating active specification and formal island
- **GIVEN** An active spec S999 has no code bindings and no downward path to a leaf, and active theorem THM999 formalizes S999
- **WHEN** `spec audit` runs
- **THEN** Both E502 (for S999) and E503 (for THM999) are reported

## Assumptions

- Grounding roles are classified as `trunk|branch|leaf|ungrounded` (specs) and `spec_grounded|supporting|ungrounded` (Lean).

## Out Of Scope

- Requiring 1-to-1 symbol bindings on high-level domain/trunk specifications.

## Outgoing Relations

- `constrains` → [S003 — Acyclic Specification Hierarchy and Conservative Policy Inheritance](../concepts/s003-acyclic-specification-hierarchy-and-conservative-policy-inherita.md) (Extends hierarchy invariants with transitive grounding reachability to code leaves (E502))
- `constrains` → [S004 — Static Python AST Binding and Safe Source Preview](../entities/s004-static-python-ast-binding-and-safe-source-preview.md) (Defines code-bound leaf specs as the terminal anchors of the specification tree)
- `constrains` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Requires Trunk-Branch-Leaf tree visualization, layered graph, and grounding indicators in the dashboard)
- `constrains` → [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md) (Requires grounded creation flags and immediate grounding feedback in CLI authoring commands)
- `constrains` → [S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix](../entities/s014-lean-4-formalization-alignment-and-separate-guarantee-matrix.md) (Establishes the dual Lean 4 formalization tree grounding invariant (E503))
- `constrains` → [S020 — Coverage Reporting, Fast Static Inspection, and Lean Formal Artifact CLI](../entities/s020-coverage-reporting-fast-static-inspection-and-lean-formal-artifa.md) (Requires tree inspection, dual formal creation CLI, and 3-dimension grounding coverage reporting)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM023 — Trunk-Branch-Leaf Dual Specification & Lean Grounding Theorem](../concepts/thm023-trunk-branch-leaf-dual-specification-lean-grounding-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
