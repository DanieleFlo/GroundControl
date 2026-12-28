---
id: S056
kind: spec
category: entities
scope: groundcontrol.cli
revision: 1
status: active
effective_policy: mutable
policy_source: S056
snapshot: 16c4736785b7
---

# S056 — Return exit code 4 from failed spec run

The spec run command SHALL exit with code 4 when RunRecord.ok is false.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.cli` | **Effective Policy:** `mutable` (from `S056`)

## Purpose

The spec run command SHALL exit with code 4 when RunRecord.ok is false.


## Requirements

### Requirement: R01 (`ubiquitous`)

The spec run command SHALL exit with code 4 when RunRecord.ok is false.

## Scenarios

#### Scenario: Approved proposal: Return exit code 4 from failed spec run
- **GIVEN** S008 REQ-02 and the CLI contract require exit code 4 for verification failure, but the run command in src/groundcontrol/cli/app.py raises typer.Exit(code=1).
- **WHEN** the behavior described by 'Return exit code 4 from failed spec run' is executed
- **THEN** The spec run command SHALL exit with code 4 when RunRecord.ok is false.

## Code Bindings

- `B357` → `groundcontrol.cli.app.run` in `src/groundcontrol/cli/app.py` (`resolved`)

## Backlinks (Referenced By)

- [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md) (`parent_of`)
- [THM008 — Machine-First CLI Envelope & Exit Code Soundness Theorem](../concepts/thm008-machine-first-cli-envelope-exit-code-soundness-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
