---
id: S070
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S070 — Distinguish complexity and traceability diagnostics

Keep E504 for Todo traceability, assign file complexity a distinct unused diagnostic code, and verify both cases with a regression test.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL keep E504 for Todo traceability, assign file complexity a distinct unused diagnostic code, and verify both cases with a regression test..

## Scenarios

#### Scenario: Approved proposal: Distinguish complexity and traceability diagnostics
- **GIVEN** While mapping spec run in FLW-0001, I found that FILE_COMPLEXITY_EXCEEDED and UNTRACKED_CODE_OR_SPEC_CHANGE both emit E504. The code alone cannot identify the failing check.
- **WHEN** the behavior described by 'Distinguish complexity and traceability diagnostics' is executed
- **THEN** Keep E504 for Todo traceability, assign file complexity a distinct unused diagnostic code, and verify both cases with a regression test.

## Code Bindings

- `B459` → `groundcontrol.services.complexity.measure_files` in `src/groundcontrol/services/complexity.py` (`resolved`)
- `B460` → `groundcontrol.services.compiler.SpecCompiler._check_todo_traceability` in `src/groundcontrol/services/compiler.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM091 — Complexity and traceability failures have independent diagnostic codes](../concepts/thm091-complexity-and-traceability-failures-have-independent-diagnostic.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
