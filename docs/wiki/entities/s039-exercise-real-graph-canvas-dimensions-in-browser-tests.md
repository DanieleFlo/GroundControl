---
id: S039
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# S039 — Exercise real graph canvas dimensions in browser tests

Add a resize assertion for the canvas and test navigable path persistence over multiple edges.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Add a resize assertion for the canvas and test navigable path persistence over multiple edges.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL add a resize assertion for the canvas and test navigable path persistence over multiple edges..

## Scenarios

#### Scenario: Approved proposal: Exercise real graph canvas dimensions in browser tests
- **GIVEN** Existing tests verify named nodes but miss clipped content when the graph canvas stays 505px wide on a 430px viewport.
- **WHEN** the behavior described by 'Exercise real graph canvas dimensions in browser tests' is executed
- **THEN** Add a resize assertion for the canvas and test navigable path persistence over multiple edges.

## Code Bindings

- `B246` → `groundcontrol.dashboard.pages.graph.register_graph_page` in `src/groundcontrol/dashboard/pages/graph.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM039 — Graph path and viewport bounds](../concepts/thm039-graph-path-and-viewport-bounds.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
