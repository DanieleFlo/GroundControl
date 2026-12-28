---
id: S003
kind: invariant
category: concepts
scope: groundcontrol.graph
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# S003 — Acyclic Specification Hierarchy and Conservative Policy Inheritance

Maintain a strictly acyclic `parent_of` hierarchy, enforce conservative policy inheritance, and guarantee Trunk-Branch-Leaf grounding reachability to code-bound leaves.

- **Kind:** `invariant` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.graph` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Maintain a strictly acyclic `parent_of` hierarchy, enforce conservative policy inheritance, and guarantee Trunk-Branch-Leaf grounding reachability to code-bound leaves.

- **Property:** parent_of is a strict partial order (irreflexive, asymmetric, acyclic) AND rank(effectivePolicy(n)) >= max(rank(declared(n)), max_{a in ancestors(n)} rank(a)) AND every active spec reaches a code-bound leaf.
- **Domain:** groundcontrol.services.graph

## Requirements

### Requirement: REQ-01 (`unwanted`)

If a `parent_of` edge introduces a self-loop or directed cycle, then `GraphService` SHALL reject the edge immediately.

### Requirement: REQ-02 (`ubiquitous`)

Effective policy resolution MUST conservatively preserve the strictest policy along all ancestors (`immutable > approval_required > mutable`).

### Requirement: REQ-03 (`ubiquitous`)

Every active specification without direct code bindings SHALL transitively reach at least one code-bound leaf specification or be reported as E502.

## Scenarios

#### Scenario: Reject cyclic parent_of edge
- **GIVEN** Node A is an ancestor of node B via `parent_of`
- **WHEN** An agent attempts to add `parent_of` from B to A
- **THEN** GraphService raises a cycle validation error and leaves edges unchanged

#### Scenario: Inherit stricter ancestor protection
- **GIVEN** Domain DOM001 has `approval_required` and child spec S010 declares `mutable`
- **WHEN** Effective policy is resolved for S010
- **THEN** Effective policy resolves to `approval_required` with `source = DOM001`

## Assumptions

- Every node belongs to at most one parent chain without cycles.

## Out Of Scope

- Cross-repository graph federation.

## Code Bindings

- `B002` → `groundcontrol.services.graph.GraphService.resolve_effective_policy` in `src/groundcontrol/services/graph.py` (`resolved`)
- `B170` → `groundcontrol.services.graph.GraphService` in `src/groundcontrol/services/graph.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md) (`depends_on`)
- [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (`constrains`)
- [THM003 — Conservative Policy Inheritance & Acyclic Hierarchy Theorem](../concepts/thm003-conservative-policy-inheritance-acyclic-hierarchy-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
