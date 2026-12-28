---
id: S057
kind: spec
category: entities
scope: groundcontrol.cli
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 9e45998136c5
---

# S057 — Route console scripts through main() so S055 takes effect

The spec and groundcontrol console scripts SHALL target groundcontrol.cli.app:main so literal glob patterns reach commands unchanged.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.cli` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

The spec and groundcontrol console scripts SHALL target groundcontrol.cli.app:main so literal glob patterns reach commands unchanged.


## Requirements

### Requirement: R01 (`ubiquitous`)

The spec and groundcontrol console scripts SHALL target groundcontrol.cli.app:main so literal glob patterns reach commands unchanged.

## Scenarios

#### Scenario: Approved proposal: Route console scripts through main() so S055 takes effect
- **GIVEN** pyproject.toml maps the spec and groundcontrol console scripts to groundcontrol.cli.app:app, which bypasses main() and its windows_expand_args=False. On Windows, spec wiki query "pyproj*" still receives pyproject.toml instead of the literal pattern.
- **WHEN** the behavior described by 'Route console scripts through main() so S055 takes effect' is executed
- **THEN** The spec and groundcontrol console scripts SHALL target groundcontrol.cli.app:main so literal glob patterns reach commands unchanged.

## Code Bindings

- `B358` → `groundcontrol.cli.app.main` in `src/groundcontrol/cli/app.py` (`resolved`)

## Backlinks (Referenced By)

- [S055 — Disable Click windows_expand_args in spec CLI entrypoint](../entities/s055-disable-click-windows-expand-args-in-spec-cli-entrypoint.md) (`parent_of`)
- [THM008 — Machine-First CLI Envelope & Exit Code Soundness Theorem](../concepts/thm008-machine-first-cli-envelope-exit-code-soundness-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
