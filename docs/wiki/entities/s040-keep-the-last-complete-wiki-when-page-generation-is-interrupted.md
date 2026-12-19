---
id: S040
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 5e1269e7b7be
---

# S040 — Keep the last complete wiki when page generation is interrupted

Stage generated pages before publishing, report the failed page clearly and preserve previously valid documents on write failures.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Stage generated pages before publishing, report the failed page clearly and preserve previously valid documents on write failures.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL stage generated pages before publishing, report the failed page clearly and preserve previously valid documents on write failures..

## Scenarios

#### Scenario: Approved proposal: Keep the last complete wiki when page generation is interrupted
- **GIVEN** Wiki compilation stopped on a Windows write error for THM020 during TSK-027, leaving a partially refreshed wiki until a successful retry.
- **WHEN** the behavior described by 'Keep the last complete wiki when page generation is interrupted' is executed
- **THEN** Stage generated pages before publishing, report the failed page clearly and preserve previously valid documents on write failures.

## Code Bindings

- `B247` → `groundcontrol.services.wiki.WikiService._publish_pages` in `src/groundcontrol/services/wiki.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM040 — Failed publication retains the previous wiki](../concepts/thm040-failed-publication-retains-the-previous-wiki.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
