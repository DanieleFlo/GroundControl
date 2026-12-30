---
id: S068
kind: spec
category: entities
scope: groundcontrol.testing
revision: 2
status: active
effective_policy: approval_required
policy_source: DOM001
---

# S068 — Report custom Lean axioms and ignore sorry in comments

Allow only the axioms built into Lean 4, report every axiom declared in formal files as E303, and skip comments and string text when searching for incomplete proofs.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.testing` | **Effective Policy:** `approval_required` (from `DOM001`)


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL allow only the axioms that Lean 4 itself provides (propext, Classical.choice and Quot.sound), which no project file declares.

### Requirement: R02 (`unwanted`)

IF a formal file declares an axiom, THEN the system SHALL report E303 with the axiom name, file and line, and fail the axiom policy in spec inspect and spec run.

### Requirement: R03 (`ubiquitous`)

The system SHALL ignore comments and plain string text when it searches formal files for sorry and axiom.

## Scenarios

#### Scenario: Custom axiom
- **GIVEN** a formal file with the line axiom cheat : False
- **WHEN** spec run checks it
- **THEN** axiom_policy fails with E303 and required_proofs still passes

#### Scenario: Word in a comment
- **GIVEN** a formal file whose nested comment contains sorry and axiom
- **WHEN** spec inspect checks it
- **THEN** lean_static passes

## Code Bindings

- `B419` → `lean_code` in `src/groundcontrol/services/lean_source.py` (`resolved`)
- `B420` → `scan_lean_files` in `src/groundcontrol/services/lean_source.py` (`resolved`)

## Backlinks (Referenced By)

- [S014 — Lean 4 Formalization Alignment and Separate Guarantee Matrix](../entities/s014-lean-4-formalization-alignment-and-separate-guarantee-matrix.md) (`parent_of`)
- [THM089 — The Lean scan ignores comments and reports the same word in code](../concepts/thm089-the-lean-scan-ignores-comments-and-reports-the-same-word-in-code.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
