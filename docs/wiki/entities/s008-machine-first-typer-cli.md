---
id: S008
kind: contract
category: entities
scope: groundcontrol.cli
revision: 6
status: active
effective_policy: mutable
policy_source: S008
---

# S008 — Machine-First Typer CLI

Expose a deterministic, machine-first Typer CLI emitting structured JSON envelopes with grounded authoring ergonomics, semantic exit codes, and context-window efficiency.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `6`
- **Scope:** `groundcontrol.cli` | **Effective Policy:** `mutable` (from `S008`)


**Chapters**

- L32-34 ~30 tok Inputs — CLI subcommand arguments, --project, --pretty, --fields, --dry-run, --wait, and…
- L36-38 ~31 tok Outputs — JSON envelope {schema_version: 1, command, ok, data, warnings, meta} on stdout with…
- L40-42 ~25 tok Preconditions — CLI operates cleanly even when optional NiceGUI UI dependencies are not installed.
- L44-47 ~54 tok Postconditions — Exit code is 0 iff ok == true (1 internal/not-found, 2 validation/schema, 3 pending…
- L49-54 ~37 tok Errors — Exit 1: runtime/not-found error
- L56-80 ~325 tok Requirements — Every CLI command SHALL emit a structured JSON envelope with schema_version = 1 and zero…
- L82-92 ~150 tok Scenarios — GIVEN A protected specification or gated exclusion rule is updated via CLI
- L94-96 ~13 tok Assumptions — Agents parse stdout strictly as JSON.
- L98-100 ~17 tok Out Of Scope — Interactive TUI prompts or TTY-dependent wizards.

## Inputs

- CLI subcommand arguments, --project, --pretty, --fields, --dry-run, --wait, and structured JSON/flag inputs

## Outputs

- JSON envelope `{schema_version: 1, command, ok, data, warnings, meta}` on stdout with semantic process exit code

## Preconditions

- CLI operates cleanly even when optional NiceGUI UI dependencies are not installed.

## Postconditions

- Exit code is 0 iff `ok == true` (1 internal/not-found, 2 validation/schema, 3 pending approval, 4 verification failed).
- Mutating commands return grounding metadata and actionable `next_actions`.

## Errors

- Exit 1: runtime/not-found error
- Exit 2: validation or E101 INVALID_SCHEMA error
- Exit 3: approval pending
- Exit 4: verification failed

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Every CLI command SHALL emit a structured JSON envelope with `schema_version = 1` and zero interactive prompts.

### Requirement: REQ-02 (`ubiquitous`)

The CLI SHALL map `ok = true` strictly to exit code 0 and non-zero semantic exit codes for validation (2), pending approval (3), and verification failure (4).

### Requirement: REQ-03 (`event_driven`)

When an agent invokes `spec bootstrap`, the CLI SHALL return rules, snapshot, active tasks, 3-dimension coverage, wiki staleness, open suggestion channel, and `next_actions` in a single call.

### Requirement: REQ-04 (`ubiquitous`)

The CLI MUST support `--dry-run`, `--wait`, `--fields` projection, `spec wiki read --level summary|outline|full`, `spec wiki query --hops N`, and atomic linking flags (`--parent`, `--refines`, `--formalizes`, `--bind`).

### Requirement: REQ-05 (`optional`)

Where an approval request offers options, `spec approvals approve` SHALL accept `--option` and SHALL refuse an option that the request does not offer.

### Requirement: REQ-06 (`event_driven`)

When a CLI command ends, the system SHALL record its name, target, outcome and time once in a local activity store outside Git. A recording failure MUST NOT change the output or exit code of the command.

## Scenarios

#### Scenario: Return exit code 3 on approval-gated mutation
- **GIVEN** A protected specification or gated exclusion rule is updated via CLI
- **WHEN** The CLI command executes without prior approval
- **THEN** The CLI emits JSON with `status: 'pending_approval'` and `approval_id`

#### Scenario: Single-call agent startup via spec bootstrap
- **GIVEN** An agent starts a new coding session in an initialized repository
- **WHEN** The agent runs `spec bootstrap`
- **THEN** The response includes `mandatory_instructions`, `coverage`, `active_tasks`, and `next_actions` with exit code 0

## Assumptions

- Agents parse stdout strictly as JSON.

## Out Of Scope

- Interactive TUI prompts or TTY-dependent wizards.

## Code Bindings

- `B006` → `groundcontrol.cli.commands.specs.node_update` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B015` → `groundcontrol.cli.app.cli` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B016` → `groundcontrol.cli.app.version` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B017` → `groundcontrol.cli.app.init` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B018` → `groundcontrol.cli.app.guide` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B019` → `groundcontrol.cli.app.status` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B020` → `groundcontrol.cli.app.overview` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B021` → `groundcontrol.cli.app.schema` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B022` → `groundcontrol.cli.app.get_entity` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B023` → `groundcontrol.cli.app.query` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B024` → `groundcontrol.cli.app.doctor` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B025` → `groundcontrol.cli.app.diff` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B026` → `groundcontrol.cli.app.audit` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B027` → `groundcontrol.cli.app.apply_batch_cmd` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B028` → `groundcontrol.cli.app.search` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B029` → `groundcontrol.cli.app.impact` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B030` → `groundcontrol.cli.app.context` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B031` → `groundcontrol.cli.app.bind` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B034` → `groundcontrol.cli.app.run` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B035` → `groundcontrol.cli.app.render` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B036` → `groundcontrol.cli.app.dashboard` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B037` → `groundcontrol.cli.app.main` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B048` → `groundcontrol.cli.commands.specs.node_create` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B049` → `groundcontrol.cli.commands.specs.node_delete` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B050` → `groundcontrol.cli.commands.specs.edge_add` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B051` → `groundcontrol.cli.commands.specs.edge_remove` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B052` → `groundcontrol.cli.commands.specs.edge_list` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B053` → `groundcontrol.cli.commands.specs.bindings_list` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)
- `B075` → `groundcontrol.cli.output.make_envelope` in `src/groundcontrol/cli/output.py` (`resolved`)
- `B076` → `groundcontrol.cli.output.emit_json` in `src/groundcontrol/cli/output.py` (`resolved`)
- `B077` → `groundcontrol.cli.runtime.CliRuntime` in `src/groundcontrol/cli/runtime.py` (`resolved`)
- `B078` → `groundcontrol.cli.runtime.get_runtime` in `src/groundcontrol/cli/runtime.py` (`resolved`)
- `B079` → `groundcontrol.cli.runtime.emit_ok` in `src/groundcontrol/cli/runtime.py` (`resolved`)
- `B080` → `groundcontrol.cli.runtime.fail_command` in `src/groundcontrol/cli/runtime.py` (`resolved`)
- `B081` → `groundcontrol.cli.runtime.read_json_input` in `src/groundcontrol/cli/runtime.py` (`resolved`)
- `B188` → `groundcontrol.cli.app.bootstrap` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B456` → `groundcontrol.storage.activity.ActivityStore` in `src/groundcontrol/storage/activity.py` (`resolved`)
- `B457` → `groundcontrol.services.activity.ActivityService` in `src/groundcontrol/services/activity.py` (`resolved`)
- `B458` → `groundcontrol.cli.runtime.read_text_input` in `src/groundcontrol/cli/runtime.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md) (CLI queues gated updates into ApprovalService)
- `parent_of` → [S056 — Return exit code 4 from failed spec run](../entities/s056-return-exit-code-4-from-failed-spec-run.md)
- `parent_of` → [S059 — Return exit code 3 from spec node update when approval is pending](../entities/s059-return-exit-code-3-from-spec-node-update-when-approval-is-pendin.md)

## Backlinks (Referenced By)

- [DOM004 — CLI & Agent Protocol](../entities/dom004-cli-agent-protocol.md) (`parent_of`)
- [S015 — Service Layer Architecture, Encapsulation, and Zero-Leak Boundaries](../entities/s015-service-layer-architecture-encapsulation-and-zero-leak-boundarie.md) (`constrains`)
- [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (`constrains`)
- [THM008 — Machine-First CLI Envelope & Exit Code Soundness Theorem](../concepts/thm008-machine-first-cli-envelope-exit-code-soundness-theorem.md) (`formalizes`)
- [S027 — Standardized SDD Specification Schema & CLI Enforcement](../entities/s027-standardized-sdd-specification-schema-cli-enforcement.md) (`depends_on`)
- [S065 — One outcome table for the CLI and the dashboard](../entities/s065-one-outcome-table-for-the-cli-and-the-dashboard.md) (`refines`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
