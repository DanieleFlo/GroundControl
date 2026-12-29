---
id: S059
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# S059 — Return exit code 3 from spec node update when approval is pending

Exit with code 3 from node update whenever the change is queued for approval, and cover it with a CLI test.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Exit with code 3 from node update whenever the change is queued for approval, and cover it with a CLI test.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL exit with code 3 from node update whenever the change is queued for approval, and cover it with a CLI test..

## Scenarios

#### Scenario: Approved proposal: Return exit code 3 from spec node update when approval is pending
- **GIVEN** spec node update S054 queued APR-083 with status pending_approval but exited 0, while the groundcontrol-workflow-hitl skill tells agents to detect gated changes through exit code 3.
- **WHEN** the behavior described by 'Return exit code 3 from spec node update when approval is pending' is executed
- **THEN** Exit with code 3 from node update whenever the change is queued for approval, and cover it with a CLI test.

## Code Bindings

- `B363` → `groundcontrol.cli.commands.specs.node_update` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM068 — Node update exits with code 3 exactly while its approval is pending](../concepts/thm068-node-update-exits-with-code-3-exactly-while-its-approval-is-pend.md) (`formalizes`)
- [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
