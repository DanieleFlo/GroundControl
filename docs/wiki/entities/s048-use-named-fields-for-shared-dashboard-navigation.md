---
id: S048
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# S048 — Use named fields for shared dashboard navigation

Use a named shell structure for both successful and failed route loads, covered by the existing failure-path tests.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Use a named shell structure for both successful and failed route loads, covered by the existing failure-path tests.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL use a named shell structure for both successful and failed route loads, covered by the existing failure-path tests..

## Scenarios

#### Scenario: Approved proposal: Use named fields for shared dashboard navigation
- **GIVEN** Adding the responsive drawer to the navigation tuple broke the error renderer which unpacked three positions.
- **WHEN** the behavior described by 'Use named fields for shared dashboard navigation' is executed
- **THEN** Use a named shell structure for both successful and failed route loads, covered by the existing failure-path tests.

## Code Bindings

- `B283` → `groundcontrol.dashboard.layout.loading_page` in `src/groundcontrol/dashboard/layout.py` (`resolved`)
- `B289` → `groundcontrol.dashboard.layout.app_shell` in `src/groundcontrol/dashboard/layout.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM051 — Named route shell survives both load outcomes](../concepts/thm051-named-route-shell-survives-both-load-outcomes.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
