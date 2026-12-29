---
id: S065
kind: spec
category: entities
scope: groundcontrol.outcomes
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# S065 — One outcome table for the CLI and the dashboard

Report the same result in the same way from every command and page, so that one kind of failure never has two exit codes or two meanings.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.outcomes` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Report the same result in the same way from every command and page, so that one kind of failure never has two exit codes or two meanings.


## Requirements

### Requirement: R01 (`ubiquitous`)

Every operation SHALL end in exactly one outcome: success, internal error, validation error, approval pending or verification failed. Its CLI exit code and its dashboard notification type MUST come from one shared table.

### Requirement: R02 (`ubiquitous`)

Each CLI error code SHALL be registered with exactly one outcome, so that the same error code has the same exit code in every command. A missing entity is an internal error (1) and rejected input is a validation error (2), as in S008.

### Requirement: R03 (`ubiquitous`)

Exit code 3 and the warning notification type of an outcome MUST be used only while an approval is pending. A failure MUST NOT use them.

### Requirement: R04 (`unwanted`)

IF a command uses an unregistered error code, or an exit code that differs from the shared table and is not a recorded legacy exception, THEN the application tests SHALL fail and name the command. A new legacy exception MUST NOT be added.

## Scenarios

#### Scenario: Missing entity in two commands
- **GIVEN** two commands that look up different kinds of entities
- **WHEN** the requested ID does not exist
- **THEN** both report NOT_FOUND with exit code 1

#### Scenario: New command with a different exit code
- **GIVEN** a new command that reports NOT_FOUND with exit code 2
- **WHEN** the application tests run
- **THEN** they fail and name the command

## Assumptions

- Commands that differ from the table today are recorded as legacy exceptions until they are migrated, because agents may depend on their exit codes.

## Out Of Scope

- The text of error messages.
- Reports that find problems, such as `spec audit`, `spec inspect` and `spec wiki lint`: they keep exit code 1.

## Code Bindings

- `B404` → `Outcome` in `src/groundcontrol/config/conventions.py` (`resolved`)

## Outgoing Relations

- `refines` → [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md)

## Backlinks (Referenced By)

- [S015 — Service Layer Architecture, Encapsulation, and Zero-Leak Boundaries](../entities/s015-service-layer-architecture-encapsulation-and-zero-leak-boundarie.md) (`parent_of`)
- [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md) (`formalizes`)
- [THM083 — The CLI and the dashboard report the same outcome](../concepts/thm083-the-cli-and-the-dashboard-report-the-same-outcome.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
