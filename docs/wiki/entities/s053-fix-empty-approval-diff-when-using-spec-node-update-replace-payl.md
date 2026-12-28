---
id: S053
kind: spec
category: entities
scope: groundcontrol.dx
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# S053 — Fix empty approval diff when using spec node update --replace-payload

When spec node update --replace-payload receives a raw payload object without a top-level payload key, wrap it under payload before applying CLI flags so approval diffs and updates reflect the replacement payload. Pending approvals keep exit code 0 for backwards compatibility with existing CLI tests.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

When spec node update --replace-payload receives a raw payload object without a top-level payload key, wrap it under payload before applying CLI flags so approval diffs and updates reflect the replacement payload. Pending approvals keep exit code 0 for backwards compatibility with existing CLI tests.


## Requirements

### Requirement: R01 (`event_driven`)

WHEN spec node update is invoked with --replace-payload and a JSON object lacking a top-level payload key, the CLI SHALL wrap that object under payload before merging --title or --scope flags so preview diffs and updates accurately reflect the replacement.

## Scenarios

#### Scenario: Wrap raw payload object when --replace-payload is set
- **GIVEN** A specification node and a JSON file containing a raw SDD-v1 payload object
- **WHEN** spec node update is invoked with --replace-payload and that file
- **THEN** The approval diff or applied node payload contains the exact replacement payload while preserving any --title or --scope flags

## Code Bindings

- `B312` → `node_update` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM027 — Standardized SDD Specification Schema Soundness Theorem](../concepts/thm027-standardized-sdd-specification-schema-soundness-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
