---
id: S062
kind: spec
category: entities
scope: groundcontrol.dx
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# S062 — Browser regression script for explorers fails on the committed version

Keep the browser regression scripts in tests/live_*.py aligned with the dashboard, and make them part of the pre-commit verification so that drift is noticed.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Keep the browser regression scripts in tests/live_*.py aligned with the dashboard, and make them part of the pre-commit verification so that drift is noticed.


## Requirements

### Requirement: R01 (`event_driven`)

WHEN tests/live_explorers.py runs against the current dashboard, the system SHALL pass its navigation, hierarchy, preview and Todos feed checks.

### Requirement: R02 (`ubiquitous`)

The commit_and_push workflow of this repository SHALL instruct the agent to run every tests/live_*.py browser script before a commit.

## Scenarios

#### Scenario: Explorer checks match the Overview
- **GIVEN** a project with Todos in every state and more than two feed batches
- **WHEN** tests/live_explorers.py runs
- **THEN** every check passes

#### Scenario: Commit workflow names the browser scripts
- **GIVEN** the commit_and_push workflow of this repository
- **WHEN** its full_verification stage is read
- **THEN** it names tests/live_*.py and says that pytest does not run them

## Outgoing Relations

- `constrains` → [S013 — Configurable Workflow State Machine with Non-Bypassable Human and Verified Gates](../entities/s013-configurable-workflow-state-machine-with-non-bypassable-human-an.md) (The commit_and_push workflow must include the browser scripts)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM084 — A commit requires every browser script to pass](../concepts/thm084-a-commit-requires-every-browser-script-to-pass.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
