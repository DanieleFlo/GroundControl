---
id: S015
kind: spec
category: entities
scope: groundcontrol.architecture
revision: 4
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# S015 — Service Layer Architecture, Encapsulation, and Zero-Leak Boundaries

Enforce strict Service Layer encapsulation behind `GroundControlEngine` so CLI and NiceGUI remain thin presentation adapters obeying Single Responsibility and Law of Demeter.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `4`
- **Scope:** `groundcontrol.architecture` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Enforce strict Service Layer encapsulation behind `GroundControlEngine` so CLI and NiceGUI remain thin presentation adapters obeying Single Responsibility and Law of Demeter.


## Requirements

### Requirement: REQ-01 (`ubiquitous`)

All domain validation, policy resolution, approval dispatching, and state mutations MUST reside in the shared Python Service Layer under `src/groundcontrol/services/`.

### Requirement: REQ-02 (`ubiquitous`)

Presentation adapters under `src/groundcontrol/cli/` and `src/groundcontrol/dashboard/` MUST NOT access `engine.repo.*` directly (Law of Demeter).

### Requirement: REQ-03 (`event_driven`)

When an approval request is resolved or marked stale, `ApprovalService` SHALL automatically mark its prior `approval_requested` notification as read.

### Requirement: REQ-04 (`ubiquitous`)

The CLI and the dashboard SHALL report the result of the same operation through the shared outcome table of S065. An adapter MUST NOT define its own meaning for an exit code or a notification type.

## Scenarios

#### Scenario: Verify presentation adapters never touch storage internals
- **GIVEN** CLI and dashboard source modules are inspected
- **WHEN** Static architectural boundary check runs
- **THEN** Zero direct `engine.repo` references exist in `cli/` or `dashboard/`

## Assumptions

- `GroundControlEngine` is the single public facade shared by CLI and dashboard.

## Out Of Scope

- Exposing an external HTTP REST microservice layer.

## Code Bindings

- `B013` → `groundcontrol.services.engine.GroundControlEngine._wire_approval_handlers` in `src/groundcontrol/services/engine.py` (`resolved`)
- `B169` → `groundcontrol.services.engine.GroundControlEngine` in `src/groundcontrol/services/engine.py` (`resolved`)
- `B233` → `groundcontrol.services.formal_artifacts.FormalArtifactService` in `src/groundcontrol/services/formal_artifacts.py` (`resolved`)

## Outgoing Relations

- `constrains` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Dashboard delegates all domain operations to GroundControlEngine)
- `constrains` → [S008 — Machine-First Typer CLI](../entities/s008-machine-first-typer-cli.md) (CLI delegates all domain operations to GroundControlEngine)
- `parent_of` → [S065 — One outcome table for the CLI and the dashboard](../entities/s065-one-outcome-table-for-the-cli-and-the-dashboard.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM015 — Service Layer Boundary & Zero-Leak Adapter Theorem](../concepts/thm015-service-layer-boundary-zero-leak-adapter-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
