---
id: S038
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# S038 — Detect lost requirements during specification migrations

For schema migrations show removed clauses alongside their destination requirement IDs. Require an explicit rationale for unmatched clauses and flag missing boundary tests in review.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

For schema migrations show removed clauses alongside their destination requirement IDs. Require an explicit rationale for unmatched clauses and flag missing boundary tests in review.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL for schema migrations show removed clauses alongside their destination requirement IDs. Require an explicit rationale for unmatched clauses and flag missing boundary tests in review..

## Scenarios

#### Scenario: Approved proposal: Detect lost requirements during specification migrations
- **GIVEN** S007 revision 6 required readable Title (ID) labels. The SDD migration to revision 7 lost this constraint. The small graph test missed the ID-only branch above 16 nodes.
- **WHEN** the behavior described by 'Detect lost requirements during specification migrations' is executed
- **THEN** For schema migrations show removed clauses alongside their destination requirement IDs. Require an explicit rationale for unmatched clauses and flag missing boundary tests in review.

## Code Bindings

- `B245` → `groundcontrol.services.specifications.SpecificationService._review_requirements` in `src/groundcontrol/services/specifications.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM038 — Changed requirements require a rationale and human approval](../concepts/thm038-changed-requirements-require-a-rationale-and-human-approval.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
