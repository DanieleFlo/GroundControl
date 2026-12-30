---
id: S069
kind: spec
category: entities
scope: groundcontrol.workflow
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S069 — Gate the removal of a parent_of edge below a protected specification

Queue an approval when removing an edge would relax the effective policy of its target or of a node below it, and apply the removal only after approval.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.workflow` | **Effective Policy:** `approval_required` (from `DOM001`)


## Requirements

### Requirement: R01 (`unwanted`)

IF removing an edge would relax the effective policy of any node, THEN the system SHALL keep the edge and queue a specification approval that lists the affected nodes with their policy before and after.

### Requirement: R02 (`event_driven`)

WHEN that approval is granted on a fresh revision of the target, the system SHALL remove the edge.

### Requirement: R03 (`event_driven`)

WHEN removing an edge relaxes no effective policy, the system SHALL remove it at once.

## Scenarios

#### Scenario: Edge from an immutable parent
- **GIVEN** a mutable specification below an immutable parent
- **WHEN** spec edge remove is invoked for that parent_of edge
- **THEN** the edge stays, an approval is queued and the command exits with code 3
- **AND** approving it removes the edge

#### Scenario: Edge that protects nothing
- **GIVEN** an edge whose removal leaves every effective policy unchanged
- **WHEN** spec edge remove is invoked
- **THEN** the edge is removed and the command exits with code 0

## Code Bindings

- `B421` → `SpecificationService.remove_edge` in `src/groundcontrol/services/specifications.py` (`resolved`)

## Backlinks (Referenced By)

- [S003 — Acyclic Specification Hierarchy and Conservative Policy Inheritance](../concepts/s003-acyclic-specification-hierarchy-and-conservative-policy-inherita.md) (`parent_of`)
- [THM088 — Removing an edge keeps protection unless it is approved](../concepts/thm088-removing-an-edge-keeps-protection-unless-it-is-approved.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
