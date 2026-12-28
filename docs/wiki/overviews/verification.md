---
id: overview:verification
category: overviews
snapshot: 9e45998136c5
summary: Latest verification run checks, diagnostics, and test results.
---

[Back to Wiki Index](../../index.md)

# GroundControl — Verification Report

> Generated deterministically from GroundControl IR | Snapshot: `9e45998136c5`


- **Run ID:** `R101`
- **Result:** `FAILED`
- **Snapshot:** `a4dbb5a33236`
- **Duration:** `124.313s`
- **Lock Updated:** `False`

## Checks

| Check | Status |
|---|---|
| `application_tests` | `failed` |
| `axiom_policy` | `passed` |
| `bindings` | `passed` |
| `complexity` | `passed` |
| `conformance` | `failed` |
| `lean_build` | `passed` |
| `required_proofs` | `passed` |
| `structure` | `failed` |
| `todo_traceability` | `failed` |

## Diagnostics

- **[E401] (error)** APPLICATION_TEST_FAILED: Application test suite failed with exit code 1.
- **[E502] (error)** UNGROUNDED_SPECIFICATION: Active specification 'S060' is ungrounded: no resolved code bindings and no downward path to a code-bound leaf.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W202] (warning)** SYMBOL_CHANGED_SINCE_VERIFIED_RUN: Bound symbol 'groundcontrol.services.todos.TodoService' changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W202] (warning)** SYMBOL_CHANGED_SINCE_VERIFIED_RUN: Bound symbol 'src/groundcontrol/dashboard/assets/js/todos.js' changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[W202] (warning)** SYMBOL_CHANGED_SINCE_VERIFIED_RUN: Bound symbol 'TodoService.inbox' changed since last verified run.
- **[W201] (warning)** SPEC_CHANGED_SINCE_VERIFIED_RUN: Specification S044 changed since last verified run.
- **[E504] (error)** UNTRACKED_CODE_OR_SPEC_CHANGE: Impacted specification 'S060' (specification added or modified since verified run) is not tracked by an in_progress or done PlanTask in an open Todo.
- **[E402] (error)** CONFORMANCE_FAILED: T001: failed execution evidence for tests/test_lean_conformance.py.
