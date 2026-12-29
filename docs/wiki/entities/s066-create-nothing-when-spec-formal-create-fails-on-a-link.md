---
id: S066
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# S066 — Create nothing when spec formal create fails on a link

Check the parent, --formalizes and --depends-on targets before saving, so that a failed command leaves no node, as spec node create --dry-run already previews.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Check the parent, --formalizes and --depends-on targets before saving, so that a failed command leaves no node, as spec node create --dry-run already previews.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL check the parent, --formalizes and --depends-on targets before saving, so that a failed command leaves no node, as spec node create --dry-run already previews..

## Scenarios

#### Scenario: Approved proposal: Create nothing when spec formal create fails on a link
- **GIVEN** spec formal create with --parent FM011 failed with "Source node 'FM011' not found", but it had already saved the theorem node without its links. Running it again then fails with "already exists", and the links must be added one by one with spec edge add.
- **WHEN** the behavior described by 'Create nothing when spec formal create fails on a link' is executed
- **THEN** Check the parent, --formalizes and --depends-on targets before saving, so that a failed command leaves no node, as spec node create --dry-run already previews.

## Code Bindings

- `B409` → `SpecificationService.create_node` in `src/groundcontrol/services/specifications.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM085 — Create commands check their links first](../concepts/thm085-create-commands-check-their-links-first.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
