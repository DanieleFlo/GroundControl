---
id: S016
kind: spec
category: entities
scope: groundcontrol.quality
revision: 2
status: active
effective_policy: mutable
policy_source: S016
snapshot: 3e0f08e79c1a
---

# S016 — End-to-End Verification, 100% Coverage, and Clean Resource Hygiene

Enforce automated 100.00% statement coverage, zero warnings, zero lint errors, E2E multi-step workflows, and EU accessibility quality gates across the repository.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.quality` | **Effective Policy:** `mutable` (from `S016`)

## Purpose

Enforce automated 100.00% statement coverage, zero warnings, zero lint errors, E2E multi-step workflows, and EU accessibility quality gates across the repository.


## Requirements

### Requirement: REQ-01 (`ubiquitous`)

The test suite MUST achieve 100.00% pytest statement coverage across `src/groundcontrol/` with `-W error::ResourceWarning`.

### Requirement: REQ-02 (`ubiquitous`)

All SQLite connections MUST be closed deterministically via `contextlib.closing`.

### Requirement: REQ-03 (`ubiquitous`)

Before completing any task or commit, `ruff check .`, `spec coverage`, `spec audit`, `spec wiki lint`, and `spec run` MUST all pass with zero errors.

## Scenarios

#### Scenario: Enforce full quality gate before release
- **GIVEN** Code and specification changes are ready for verification
- **WHEN** The verification suite (`pytest --cov-fail-under=100 -W error::ResourceWarning`, `ruff check .`, `spec audit`, `spec run`) executes
- **THEN** All tests pass at 100.00% coverage with zero ResourceWarnings, zero Ruff issues, and zero audit errors

## Assumptions

- Use `uv run --no-sync` on Windows when `spec dashboard` is running to avoid executable lock errors.

## Out Of Scope

- Performance load-testing against multi-million-file monorepos.

## Code Bindings

- `B014` → `groundcontrol.storage.index.SearchIndex._session` in `src/groundcontrol/storage/index.py` (`resolved`)

## Outgoing Relations

- `depends_on` → [S002 — Unified Verification Pipeline Always Runs Application Tests](../entities/s002-unified-verification-pipeline-always-runs-application-tests.md) (Quality gates run via pytest and `spec run`)

## Backlinks (Referenced By)

- [DOM004 — CLI & Agent Protocol](../entities/dom004-cli-agent-protocol.md) (`parent_of`)
- [THM016 — 100% Coverage & Zero-Warning Quality Gate Theorem](../concepts/thm016-100-coverage-zero-warning-quality-gate-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
