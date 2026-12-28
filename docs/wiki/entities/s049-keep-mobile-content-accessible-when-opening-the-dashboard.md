---
id: S049
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3db7ac0ccd86
---

# S049 — Keep mobile content accessible when opening the dashboard

Start the drawer collapsed on narrow screens with a labeled menu toggle. Exercise fresh loads in browser tests.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Start the drawer collapsed on narrow screens with a labeled menu toggle. Exercise fresh loads in browser tests.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL start the drawer collapsed on narrow screens with a labeled menu toggle. Exercise fresh loads in browser tests..

## Scenarios

#### Scenario: Approved proposal: Keep mobile content accessible when opening the dashboard
- **GIVEN** At 390px a reload opens the global navigation drawer on top of Todo controls, preventing direct editing.
- **WHEN** the behavior described by 'Keep mobile content accessible when opening the dashboard' is executed
- **THEN** Start the drawer collapsed on narrow screens with a labeled menu toggle. Exercise fresh loads in browser tests.

## Code Bindings

- `B284` → `groundcontrol.dashboard.layout.app_shell` in `src/groundcontrol/dashboard/layout.py` (`resolved`)
- `B290` → `groundcontrol.dashboard.layout._loading_navigation` in `src/groundcontrol/dashboard/layout.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM052 — Narrow viewport initially exposes an accessible menu](../concepts/thm052-narrow-viewport-initially-exposes-an-accessible-menu.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
