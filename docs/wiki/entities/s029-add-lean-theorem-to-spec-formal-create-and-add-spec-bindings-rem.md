---
id: S029
kind: spec
category: entities
scope: groundcontrol.dx
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3260ee4163d4
---

# S029 — Add --lean-theorem to spec formal create and add spec bindings remove

Validate --lean-theorem declarations during spec formal create and provide policy-governed spec bindings remove.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Validate --lean-theorem declarations during spec formal create and provide policy-governed spec bindings remove.


## Requirements

### Requirement: R01 (`event_driven`)

WHEN spec formal create is invoked with --lean-theorem and --path, the system SHALL validate that the declared Lean 4 theorem exists in the target file and store payload.lean_theorem.

### Requirement: R02 (`event_driven`)

WHEN spec bindings remove is invoked for a binding ID, the system SHALL remove bindings on mutable specs directly, queue HITL approval (exit code 3) for approval_required specs, and reject removal on immutable specs (exit code 2).

## Scenarios

#### Scenario: Validated --lean-theorem creation
- **GIVEN** a Lean 4 file containing theorem formal_create_and_binding_remove_policy_soundness
- **WHEN** spec formal create is executed with --lean-theorem and --path
- **THEN** the theorem node is created with payload.lean_theorem populated and invalid theorem names are rejected with exit code 2

#### Scenario: Policy-governed binding removal
- **GIVEN** code bindings attached to mutable, approval_required, and immutable specs
- **WHEN** spec bindings remove is invoked for each binding
- **THEN** mutable bindings are removed immediately, protected bindings enter HITL approval queue (exit code 3), and immutable bindings are rejected (exit code 2)

## Code Bindings

- `B228` → `groundcontrol.cli.commands.specs.bindings_remove` in `src/groundcontrol/cli/commands/specs.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM029 — Lean Theorem Validation and Governed Binding Removal Soundness Theorem](../concepts/thm029-lean-theorem-validation-and-governed-binding-removal-soundness-t.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
