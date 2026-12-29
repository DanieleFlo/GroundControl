---
id: S045
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 268212501f48
---

# S045 — Make CLI JSON reliably UTF-8 on Windows

Configure a UTF-8 JSON output boundary, preserve valid non-ASCII text in redirected output, and test Windows non-UTF-8 console or pipe encodings. Document a local virtual-environment invocation and encoding workaround for startup.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Configure a UTF-8 JSON output boundary, preserve valid non-ASCII text in redirected output, and test Windows non-UTF-8 console or pipe encodings. Document a local virtual-environment invocation and encoding workaround for startup.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL configure a UTF-8 JSON output boundary, preserve valid non-ASCII text in redirected output, and test Windows non-UTF-8 console or pipe encodings. Document a local virtual-environment invocation and encoding workaround for startup..

## Scenarios

#### Scenario: Approved proposal: Make CLI JSON reliably UTF-8 on Windows
- **GIVEN** On Windows, redirected spec wiki read S007 and S021 failed with UnicodeEncodeError in cli/output.py because cp1252 cannot encode arrows. Todo evidence also displayed corrupt accented characters.
- **WHEN** the behavior described by 'Make CLI JSON reliably UTF-8 on Windows' is executed
- **THEN** Configure a UTF-8 JSON output boundary, preserve valid non-ASCII text in redirected output, and test Windows non-UTF-8 console or pipe encodings. Document a local virtual-environment invocation and encoding workaround for startup.

## Code Bindings

- `B280` → `groundcontrol.cli.output.emit_json` in `src/groundcontrol/cli/output.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM048 — UTF-8 JSON wire round trip](../concepts/thm048-utf-8-json-wire-round-trip.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
