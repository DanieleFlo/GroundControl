---
id: S050
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# S050 — Document a Windows fallback for verification without uv cache writes

Document running the project .venv executables directly or setting a writable UV_CACHE_DIR in the verification skill.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Document running the project .venv executables directly or setting a writable UV_CACHE_DIR in the verification skill.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL document running the project .venv executables directly or setting a writable UV_CACHE_DIR in the verification skill..

## Scenarios

#### Scenario: Approved proposal: Document a Windows fallback for verification without uv cache writes
- **GIVEN** uv run --no-sync failed on the sandbox interpreter cache with Access denied despite a working project virtual environment.
- **WHEN** the behavior described by 'Document a Windows fallback for verification without uv cache writes' is executed
- **THEN** Document running the project .venv executables directly or setting a writable UV_CACHE_DIR in the verification skill.

## Code Bindings

- `B285` → `groundcontrol.services.skills.SkillService.list_bundled_skills` in `src/groundcontrol/services/skills.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM053 — Verification fallback avoids an unwritable cache](../concepts/thm053-verification-fallback-avoids-an-unwritable-cache.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
