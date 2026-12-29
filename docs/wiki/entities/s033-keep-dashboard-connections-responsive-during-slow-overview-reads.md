---
id: S033
kind: spec
category: entities
scope: groundcontrol.ui
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# S033 — Keep dashboard connections responsive during slow overview reads

Batch graph policy resolution and reuse per-request status and coverage. Move slow read-only work off the NiceGUI event loop, and verify delayed routes with a real browser heartbeat test.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.ui` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Batch graph policy resolution and reuse per-request status and coverage. Move slow read-only work off the NiceGUI event loop, and verify delayed routes with a real browser heartbeat test.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL batch graph policy resolution and reuse per-request status and coverage. Move slow read-only work off the NiceGUI event loop, and verify delayed routes with a real browser heartbeat test..

## Scenarios

#### Scenario: Approved proposal: Keep dashboard connections responsive during slow overview reads
- **GIVEN** On this repository overview takes several seconds. Adding two seconds to each status call during a read-only browser check triggered the reconnect banner. The normal route loaded successfully.
- **WHEN** the behavior described by 'Keep dashboard connections responsive during slow overview reads' is executed
- **THEN** Batch graph policy resolution and reuse per-request status and coverage. Move slow read-only work off the NiceGUI event loop, and verify delayed routes with a real browser heartbeat test.

## Code Bindings

- `B236` → `groundcontrol.services.graph.GraphService.effective_policies` in `src/groundcontrol/services/graph.py` (`resolved`)
- `B237` → `groundcontrol.services.engine.GroundControlEngine.overview` in `src/groundcontrol/services/engine.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM003 — Conservative Policy Inheritance & Acyclic Hierarchy Theorem](../concepts/thm003-conservative-policy-inheritance-acyclic-hierarchy-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
