---
id: S026
kind: spec
category: entities
scope: groundcontrol.exclusions
revision: 3
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S026 — File, Symbol, and Inline Code Exclusion Rules & Dedicated Management Page

Allow projects to explicitly exclude files, directories, Python symbols, line regions, and inline-annotated code blocks from coverage and search/RAG indexing with mandatory rationale, transparent coverage accounting, HITL governance, and a dedicated `/exclusions` management page.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol.exclusions` | **Effective Policy:** `approval_required` (from `DOM001`)


**Chapters**

- L27-47 ~330 tok Requirements — GroundControl SHALL support three configured exclusion rule kinds (path_glob…
- L49-59 ~195 tok Scenarios — GIVEN A project defines src/generated/auto.py and adds a path_glob rule src/generated/…
- L61-63 ~31 tok Assumptions — Changing exclusion rules updates .spec/config.json and therefore invalidates stale…
- L65-67 ~26 tok Out Of Scope — Excluding authoritative .spec/ metadata or disabling structural IR integrity checks.

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

GroundControl SHALL support three configured exclusion rule kinds (`path_glob`, `symbol_pattern`, `code_region`) stored in `.spec/config.json` plus three `tokenize`-parsed inline Python comment directives (`# groundcontrol: ignore`, `# groundcontrol: ignore-file`, `# groundcontrol: ignore-start/end`).

### Requirement: REQ-02 (`ubiquitous`)

Every exclusion rule MUST require a non-empty `reason`, reject path traversal (`..` / absolute paths), never match authoritative `.spec/` metadata, and have zero effect when `enabled = false`.

### Requirement: REQ-03 (`ubiquitous`)

Coverage reports MUST transparently satisfy the conservation invariant `total_required_symbols + excluded_symbols_count == total_discovered_symbols`.

### Requirement: REQ-04 (`event_driven`)

When an agent mutates exclusion rules via `spec ignore add|toggle|remove` and `process_modification` is `approval_gated`, the Service Layer SHALL queue an HITL approval with Before/After diff in `/approvals`.

### Requirement: REQ-05 (`ubiquitous`)

The NiceGUI dashboard SHALL expose a dedicated `/exclusions` page with 4 live KPIs, an Add Rule form with live impact preview (disabled in `--read-only`), paginated Configured Rules, Live Excluded Preview, and Inline Directives Guide & scanner.

## Scenarios

#### Scenario: Exclude generated directory transparently from coverage
- **GIVEN** A project defines `src/generated/auto.py` and adds a `path_glob` rule `src/generated/**` with a valid reason
- **WHEN** `spec coverage` runs
- **THEN** `auto.py` symbols are counted in `excluded_symbols_count`, `required + excluded == discovered`, and `coverage_pct` reflects remaining required symbols

#### Scenario: Gate agent CLI exclusion changes behind HITL approvals
- **GIVEN** `approval_modes['process_modification']` is `approval_gated`
- **WHEN** An agent runs `spec ignore add --kind path_glob --pattern 'src/generated/**' --reason 'Generated'`
- **THEN** The CLI exits with code 3 and queues an approval request in `/approvals` without immediately mutating `config.json`

## Assumptions

- Changing exclusion rules updates `.spec/config.json` and therefore invalidates stale verification snapshots.

## Out Of Scope

- Excluding authoritative `.spec/` metadata or disabling structural IR integrity checks.

## Code Bindings

- `B196` → `groundcontrol.services.exclusions.parse_inline_directives` in `src/groundcontrol/services/exclusions.py` (`resolved`)
- `B197` → `groundcontrol.cli.commands.exclusions.ignore_list` in `src/groundcontrol/cli/commands/exclusions.py` (`resolved`)
- `B198` → `groundcontrol.cli.commands.exclusions.ignore_preview` in `src/groundcontrol/cli/commands/exclusions.py` (`resolved`)
- `B199` → `groundcontrol.cli.commands.exclusions.ignore_add` in `src/groundcontrol/cli/commands/exclusions.py` (`resolved`)
- `B200` → `groundcontrol.cli.commands.exclusions.ignore_toggle` in `src/groundcontrol/cli/commands/exclusions.py` (`resolved`)
- `B201` → `groundcontrol.cli.commands.exclusions.ignore_remove` in `src/groundcontrol/cli/commands/exclusions.py` (`resolved`)
- `B202` → `groundcontrol.ir.models.ExclusionKind` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B203` → `groundcontrol.ir.models.ExclusionScope` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B204` → `groundcontrol.ir.models.ExclusionRule` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B205` → `groundcontrol.services.exclusions.ExclusionService` in `src/groundcontrol/services/exclusions.py` (`resolved`)
- `B206` → `groundcontrol.dashboard.pages.exclusions.register_exclusions_page` in `src/groundcontrol/dashboard/pages/exclusions.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S004 — Static Python AST Binding and Safe Source Preview](../entities/s004-static-python-ast-binding-and-safe-source-preview.md) (Integrates with static AST binding & required symbol coverage)
- `depends_on` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Exposes dedicated /exclusions management page in the NiceGUI dashboard)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM026 — Transparent Code Exclusions & Protected .spec/ Boundary Theorem](../concepts/thm026-transparent-code-exclusions-protected-spec-boundary-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
