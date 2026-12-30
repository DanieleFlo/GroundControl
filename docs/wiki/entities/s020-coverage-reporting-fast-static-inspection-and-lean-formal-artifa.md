---
id: S020
kind: contract
category: entities
scope: groundcontrol.cli.coverage
revision: 4
status: active
effective_policy: mutable
policy_source: S020
---

# S020 — Coverage Reporting, Fast Static Inspection, and Lean Formal Artifact CLI

Expose dedicated CLI commands for 3-dimension coverage, hierarchical tree inspection, fast static diagnostics (`spec inspect`), and Lean 4 formal artifact authoring.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.cli.coverage` | **Effective Policy:** `mutable` (from `S020`)


**Chapters**

- L32-34 ~29 tok Inputs — Optional flags --suggest, --root, --kind, --ungrounded-only, --formalizes, --used-by…
- L36-38 ~34 tok Outputs — Structured JSON reports for 3-dimension coverage, Trunk-Branch-Leaf tree, static inspect…
- L40-42 ~14 tok Preconditions — Project is initialized under .spec/.
- L44-47 ~57 tok Postconditions — spec inspect never mutates .spec/spec.lock and always sets replaces_spec_run = false.
- L49-52 ~28 tok Errors — Exit 1: missing artifact/spec
- L54-70 ~202 tok Requirements — spec inspect SHALL run fast static diagnostics (structure, bindings, Lean static checks)…
- L72-82 ~119 tok Scenarios — GIVEN A workspace has an existing verified spec.lock
- L84-86 ~26 tok Assumptions — Agents use spec inspect during rapid iteration and spec run for final verification.
- L88-90 ~22 tok Out Of Scope — Replacing spec run with spec inspect for verified workflow gates.

## Inputs

- Optional flags `--suggest`, `--root`, `--kind`, `--ungrounded-only`, `--formalizes`, `--used-by`, `--spec`

## Outputs

- Structured JSON reports for 3-dimension coverage, Trunk-Branch-Leaf tree, static inspect diagnostics, and formal artifacts

## Preconditions

- Project is initialized under `.spec/`.

## Postconditions

- `spec inspect` never mutates `.spec/spec.lock` and always sets `replaces_spec_run = false`.
- `spec coverage` reports Code->Spec, Spec->Code Grounding, and Lean->Spec Formalization as three separate dimensions.

## Errors

- Exit 1: missing artifact/spec
- Exit 2: missing grounding link when creating active formal artifact

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

`spec inspect` SHALL run fast static diagnostics (structure, bindings, Lean static checks) and MUST NOT mutate `.spec/spec.lock`.

### Requirement: REQ-02 (`ubiquitous`)

`spec coverage` SHALL separately report Code->Spec symbol coverage, Spec->Code tree grounding, and Lean->Spec formal coverage.

### Requirement: REQ-03 (`event_driven`)

When an agent runs `spec formal create` for an active formal artifact, the CLI SHALL require `--formalizes` or `--used-by` grounding links (unless `--status draft`).

### Requirement: R9 (`event_driven`)

WHEN inspecting or verifying Python files, the compiler SHALL reject scores above the configured limit using logical statements, unique specifications and AST decision complexity with actionable diagnostics.

## Scenarios

#### Scenario: Run static inspect without touching spec.lock
- **GIVEN** A workspace has an existing verified `spec.lock`
- **WHEN** An agent runs `spec inspect`
- **THEN** Static diagnostics are returned with `replaces_spec_run: false` and `spec.lock` remains unchanged

#### Scenario: TSK-009
- **GIVEN** a file at the configured score limit
- **WHEN** a new branch exceeds the limit
- **THEN** inspect and run fail with a path, metrics and refactoring guidance

## Assumptions

- Agents use `spec inspect` during rapid iteration and `spec run` for final verification.

## Out Of Scope

- Replacing `spec run` with `spec inspect` for verified workflow gates.

## Code Bindings

- `B032` → `groundcontrol.cli.app.coverage` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B033` → `groundcontrol.cli.app.inspect` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B042` → `groundcontrol.cli.commands.approvals.approvals_request_changes` in `src/groundcontrol/cli/commands/approvals.py` (`resolved`)
- `B054` → `groundcontrol.cli.commands.specs.bindings_get` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B055` → `groundcontrol.cli.commands.specs.formal_list` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B056` → `groundcontrol.cli.commands.specs.formal_get` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B066` → `groundcontrol.cli.commands.workflow.instructions_update` in `src/groundcontrol/cli/commands/workflow.py` (`resolved`)
- `B189` → `groundcontrol.cli.app.tree` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B190` → `groundcontrol.cli.commands.specs.formal_create` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B230` → `groundcontrol.services.complexity.measure_files` in `src/groundcontrol/services/complexity.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S004 — Static Python AST Binding and Safe Source Preview](../entities/s004-static-python-ast-binding-and-safe-source-preview.md) (Coverage and binding inspection build on static AST bindings)
- `depends_on` → [S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix](../entities/s014-lean-4-formalization-alignment-and-separate-guarantee-matrix.md) (Formal CLI exposes Lean 4 alignment and artifact inspection)

## Backlinks (Referenced By)

- [DOM004 — CLI & Agent Protocol](../entities/dom004-cli-agent-protocol.md) (`parent_of`)
- [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (`constrains`)
- [THM020 — Static Inspect Lock Preservation & Separate Coverage Dimensions Theorem](../concepts/thm020-static-inspect-lock-preservation-separate-coverage-dimensions-th.md) (`formalizes`)
- [THM032 — Increasing file metrics preserves a refactoring requirement](../concepts/thm032-increasing-file-metrics-preserves-a-refactoring-requirement.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
