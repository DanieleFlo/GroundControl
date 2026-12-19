---
id: S001
kind: constraint
category: concepts
scope: groundcontrol
revision: 3
status: active
effective_policy: approval_required
policy_source: S001
snapshot: 5e1269e7b7be
---

# S001 — Strict English-Only Repository Language

Enforce strict English across every repository source file, CLI response, UI label, test, and specification.

- **Kind:** `constraint` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol` | **Effective Policy:** `approval_required` (from `S001`)

## Purpose

Enforce strict English across every repository source file, CLI response, UI label, test, and specification.

- **Rule:** All repository code, identifiers, docstrings, CLI outputs, UI labels, notifications, tests, and specifications MUST be written strictly in English.
- **Rationale:** Guarantees consistent machine parsing, cross-session agent alignment, and international maintainability.

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

All source code, identifiers, comments, and docstrings SHALL be written strictly in English.

### Requirement: REQ-02 (`ubiquitous`)

All CLI output, dashboard UI labels, notifications, error messages, tests, and specifications MUST be written strictly in English.

## Scenarios

#### Scenario: Repository language audit
- **GIVEN** Any code, UI, test, or specification artifact is authored in the repository
- **WHEN** The artifact is reviewed or compiled into AGENTS.md and the LLM Wiki
- **THEN** Every identifier, label, message, and specification clause is strictly in English

## Assumptions

- Human-to-agent chat language is independent of repository artifacts.

## Out Of Scope

- Translating external raw reference documents placed under docs/raw/.

## Outgoing Relations

- `constrains` → [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (All UI labels and notifications must be in English)
- `constrains` → [DOM004 — CLI & Agent Protocol](../entities/dom004-cli-agent-protocol.md) (All CLI messages and outputs must be in English)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM001 — English-Only All-Surfaces Theorem](../concepts/thm001-english-only-all-surfaces-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
