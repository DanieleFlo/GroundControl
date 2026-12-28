---
id: S041
kind: spec
category: entities
scope: groundcontrol.compiler
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# S041 — Robust pytest command detection for JUnit conformance evidence

Recognize pytest invocations across direct, path-qualified, module, and wrapper commands so spec run always generates JUnit XML conformance evidence without duplicating user flags.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.compiler` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Recognize pytest invocations across direct, path-qualified, module, and wrapper commands so spec run always generates JUnit XML conformance evidence without duplicating user flags.


## Requirements

### Requirement: R01 (`event_driven`)

WHEN testing.command invokes pytest via bare name, explicit executable path, python -m pytest, or package-manager run wrappers under runner pytest, the system SHALL detect pytest and append JUnit XML evidence flags without duplicating existing --junitxml or junit_family options.

### Requirement: R02 (`unwanted`)

IF conformance evidence is required and testing.command is not recognized as pytest, THEN the system SHALL report an explicit E402 runner-unsupported diagnostic instead of an ambiguous missing-evidence error.

## Scenarios

#### Scenario: Explicit venv pytest path
- **GIVEN** a project configures testing.command with .venv/bin/pytest or .venv\\Scripts\\pytest.exe and an active differential test node
- **WHEN** spec run executes the test suite
- **THEN** JUnit XML evidence is generated and conformance passes

#### Scenario: Unsupported non-pytest runner
- **GIVEN** a project configures a non-pytest command with an active differential test node
- **WHEN** spec run executes the test suite
- **THEN** spec run fails conformance with an explicit CONFORMANCE_RUNNER_UNSUPPORTED diagnostic

## Code Bindings

- `B248` → `groundcontrol.services.compiler.is_pytest_command` in `src/groundcontrol/services/compiler.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM041 — Pytest command detection and non-duplicating JUnit attachment soundness](../concepts/thm041-pytest-command-detection-and-non-duplicating-junit-attachment-so.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
