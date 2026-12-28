---
id: overview:verification
category: overviews
snapshot: 16c4736785b7
summary: Latest verification run checks, diagnostics, and test results.
---

[Back to Wiki Index](../../index.md)

# GroundControl — Verification Report

> Generated deterministically from GroundControl IR | Snapshot: `16c4736785b7`


- **Run ID:** `R091`
- **Result:** `FAILED`
- **Snapshot:** `0bf40edf8772`
- **Duration:** `91.301s`
- **Lock Updated:** `False`

## Checks

| Check | Status |
|---|---|
| `application_tests` | `passed` |
| `axiom_policy` | `passed` |
| `bindings` | `passed` |
| `complexity` | `passed` |
| `conformance` | `passed` |
| `lean_build` | `passed` |
| `required_proofs` | `passed` |
| `structure` | `failed` |
| `todo_traceability` | `failed` |

## Diagnostics

- **[E502] (error)** UNGROUNDED_SPECIFICATION: Active specification 'S058' is ungrounded: no resolved code bindings and no downward path to a code-bound leaf.
- **[E502] (error)** UNGROUNDED_SPECIFICATION: Active specification 'S059' is ungrounded: no resolved code bindings and no downward path to a code-bound leaf.
- **[E504] (error)** UNTRACKED_CODE_OR_SPEC_CHANGE: Impacted specification 'S058' (specification added or modified since verified run) is not tracked by an in_progress or done PlanTask in an open Todo.
- **[E504] (error)** UNTRACKED_CODE_OR_SPEC_CHANGE: Impacted specification 'S059' (specification added or modified since verified run) is not tracked by an in_progress or done PlanTask in an open Todo.
- **[E702] (error)** SNAPSHOT_CHANGED_DURING_RUN: Snapshot or test inputs changed during verification (0bf40edf8772 -> 426e757bfa0a). Lockfile will not be updated.
