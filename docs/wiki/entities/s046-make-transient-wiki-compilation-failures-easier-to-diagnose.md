---
id: S046
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# S046 — Make transient wiki compilation failures easier to diagnose

Keep a concise failure record with the snapshot, failed phase and cause so a successful retry does not obscure intermittent failures.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Keep a concise failure record with the snapshot, failed phase and cause so a successful retry does not obscure intermittent failures.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL keep a concise failure record with the snapshot, failed phase and cause so a successful retry does not obscure intermittent failures..

## Scenarios

#### Scenario: Approved proposal: Make transient wiki compilation failures easier to diagnose
- **GIVEN** An initial wiki compile failed with 115 stale pages after a specification edit. Repeating the same command succeeded without changes.
- **WHEN** the behavior described by 'Make transient wiki compilation failures easier to diagnose' is executed
- **THEN** Keep a concise failure record with the snapshot, failed phase and cause so a successful retry does not obscure intermittent failures.

## Code Bindings

- `B281` → `groundcontrol.services.wiki.WikiService.record_compile_failure` in `src/groundcontrol/services/wiki.py` (`resolved`)
- `B286` → `groundcontrol.services.wiki.WikiService.compile_wiki` in `src/groundcontrol/services/wiki.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM049 — Successful wiki retry preserves failure evidence](../concepts/thm049-successful-wiki-retry-preserves-failure-evidence.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
