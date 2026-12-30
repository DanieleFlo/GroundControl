---
id: S002
kind: contract
category: entities
scope: groundcontrol.compiler
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S002 — Unified Verification Pipeline Always Runs Application Tests

Execute the full unified verification pipeline (`spec run`) without silently skipping application tests and update `spec.lock` atomically only on a clean, unchanged snapshot.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.compiler` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L32-34 ~28 tok Inputs — Configured project workspace, IR nodes/edges, AST bindings, Lean project, and…
- L36-38 ~33 tok Outputs — Persisted RunRecord (R###) with independent check statuses, diagnostics, test summary…
- L40-42 ~21 tok Preconditions — Workspace is initialized under .spec/ with valid config.json.
- L44-48 ~89 tok Postconditions — Application tests are executed regardless of earlier static/IR/Lean failures.
- L50-60 ~112 tok Errors — E102: Structural IR reference error
- L62-78 ~264 tok Requirements — The verification pipeline SHALL always attempt to execute the configured application test…
- L80-96 ~305 tok Scenarios — GIVEN All application tests, bindings, structure, and required Lean checks pass
- L98-100 ~24 tok Assumptions — Configured pytest command is executable inside the workspace virtual environment.
- L102-104 ~22 tok Out Of Scope — Remote CI orchestration beyond local deterministic spec run execution.

## Inputs

- Configured project workspace, IR nodes/edges, AST bindings, Lean project, and TestingConfig command

## Outputs

- Persisted RunRecord (R###) with independent check statuses, diagnostics, test summary, and conditional spec.lock update

## Preconditions

- Workspace is initialized under `.spec/` with valid `config.json`.

## Postconditions

- Application tests are executed regardless of earlier static/IR/Lean failures.
- `spec.lock` is updated atomically if and only if all required checks pass and snapshotBefore == snapshotAfter.
- When require_todo_traceability is true and a verified spec.lock baseline exists, spec.lock MUST NOT update while E504 diagnostics are present.

## Errors

- E102: Structural IR reference error
- E103: Hierarchy cycle detected
- E205: Missing or ambiguous code binding
- E301: Lean build or proof verification failure
- E401: Application test suite failed
- E501: Uncovered required Python symbols
- E702: Workspace snapshot drifted during verification run
- E703: Lockfile or verification execution error
- E504: Untracked code, asset, or specification change lacking an active Todo plan task

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

The verification pipeline SHALL always attempt to execute the configured application test suite even when IR, binding, or Lean checks fail.

### Requirement: REQ-02 (`event_driven`)

When the workspace snapshot changes between run start and run completion, the compiler SHALL emit E702 and MUST NOT update `.spec/spec.lock`.

### Requirement: REQ-03 (`state_driven`)

While `require_lean` is true, `spec run` SHALL require `lean_build`, `required_proofs`, and `axiom_policy` to pass before updating `.spec/spec.lock`.

### Requirement: REQ-04 (`state_driven`)

While require_todo_traceability is true and a verified spec.lock baseline exists, both spec inspect and spec run SHALL compare current code/asset bindings and specification revisions/digests against the verified lockfile baseline and SHALL emit blocking error E504 UNTRACKED_CODE_OR_SPEC_CHANGE for every impacted specification not declared in spec_ids of at least one in_progress or done PlanTask within an open (planned or failed) Todo.

## Scenarios

#### Scenario: Update lockfile only on passing stable snapshot
- **GIVEN** All application tests, bindings, structure, and required Lean checks pass
- **WHEN** `spec run` completes with snapshotBefore == snapshotAfter
- **THEN** `.spec/spec.lock` is atomically updated to the verified snapshot and `lock_updated` is true

#### Scenario: Preserve prior lockfile on failure or drift
- **GIVEN** A previous verified `spec.lock` exists and either a test fails or a file changes mid-run
- **WHEN** `spec run` finishes
- **THEN** `RunRecord.ok` is false, `lock_updated` is false, and the previous `spec.lock` remains untouched

#### Scenario: Block untracked code or spec changes via E504
- **GIVEN** require_todo_traceability is true and spec.lock holds a verified run baseline
- **WHEN** a bound source/asset file or a specification changes without an in_progress or done PlanTask in an open Todo listing that specification in spec_ids
- **THEN** both spec inspect and spec run emit blocking error E504 UNTRACKED_CODE_OR_SPEC_CHANGE naming the impacted specification and spec.lock is not updated
- **AND** When require_todo_traceability is false or no verified spec.lock baseline exists yet, E504 is not emitted.

## Assumptions

- Configured pytest command is executable inside the workspace virtual environment.

## Out Of Scope

- Remote CI orchestration beyond local deterministic `spec run` execution.

## Code Bindings

- `B001` → `groundcontrol.services.compiler.SpecCompiler.run` in `src/groundcontrol/services/compiler.py` (`resolved`)
- `B111` → `groundcontrol.dashboard.pages.verification.register_verification_pages` in `src/groundcontrol/dashboard/pages/verification.py` (`resolved`)
- `B168` → `groundcontrol.services.compiler.SpecCompiler` in `src/groundcontrol/services/compiler.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S003 — Acyclic Specification Hierarchy and Conservative Policy Inheritance](../concepts/s003-acyclic-specification-hierarchy-and-conservative-policy-inherita.md) (Compiler validates acyclic hierarchy)
- `depends_on` → [S004 — Static Python AST Binding and Safe Source Preview](../entities/s004-static-python-ast-binding-and-safe-source-preview.md) (Compiler resolves AST bindings and fingerprints)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (`depends_on`)
- [S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix](../entities/s014-lean-4-formalization-alignment-and-separate-guarantee-matrix.md) (`depends_on`)
- [S016 — End-to-End Verification, 100% Coverage, and Clean Resource Hygiene](../entities/s016-end-to-end-verification-100-coverage-and-clean-resource-hygiene.md) (`depends_on`)
- [THM002 — Unified Verification Always-Run Tests & Snapshot Stability Theorem](../concepts/thm002-unified-verification-always-run-tests-snapshot-stability-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)
- [THM063 — Backward-chaining traceability gate soundness (E504)](../concepts/thm063-backward-chaining-traceability-gate-soundness-e504.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
