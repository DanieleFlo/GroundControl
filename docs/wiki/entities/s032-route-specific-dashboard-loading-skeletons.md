---
id: S032
kind: spec
category: entities
scope: groundcontrol.dashboard.loading
revision: 1
status: active
effective_policy: mutable
policy_source: S007
snapshot: 16c4736785b7
---

# S032 — Route-specific dashboard loading skeletons

Anticipate the destination layout while data loads and keep navigation stable.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dashboard.loading` | **Effective Policy:** `mutable` (from `S007`)

## Purpose

Anticipate the destination layout while data loads and keep navigation stable.


## Requirements

### Requirement: REQ-01 (`event_driven`)

WHEN opening a dashboard route, the initial response SHALL render the actual navigation and reserve the destination header, controls, cards and panel geometry before expensive data access.

### Requirement: REQ-02 (`ubiquitous`)

Each route MUST mirror the order, number and responsive widths of its principal regions. Detail routes SHALL use their own layout or their matching parent explorer.

### Requirement: REQ-03 (`state_driven`)

WHILE awaiting data, placeholders SHALL appear only after a short delay, expose loading status and animate unless reduced motion is requested. Success and failure MUST clear placeholders. Live refresh MUST preserve user input.

## Scenarios

#### Scenario: Overview
- **GIVEN** a delayed overview
- **WHEN** the browser receives the initial shell
- **THEN** four KPI cards precede the paired panels and activity region

#### Scenario: Explorers
- **GIVEN** a delayed binding or graph route
- **WHEN** the skeleton appears
- **THEN** bindings reserve the left list and wider detail pane while the graph reserves its right inspector

#### Scenario: Workflow navigation
- **GIVEN** a delayed workflows list
- **WHEN** the user opens task detail
- **THEN** the task diagram replaces the list form and task rows

## Code Bindings

- `B234` → `groundcontrol.dashboard.skeleton.render_skeleton` in `src/groundcontrol/dashboard/skeleton.py` (`resolved`)
- `B235` → `groundcontrol.dashboard.layout._loading_navigation` in `src/groundcontrol/dashboard/layout.py` (`resolved`)

## Backlinks (Referenced By)

- [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (`parent_of`)
- [THM033 — Only pending loads past the delay show a skeleton](../concepts/thm033-only-pending-loads-past-the-delay-show-a-skeleton.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
