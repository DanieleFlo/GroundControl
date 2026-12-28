---
id: S055
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 16c4736785b7
---

# S055 — Disable Click windows_expand_args in spec CLI entrypoint

Invoke Typer/Click with windows_expand_args=False in groundcontrol.cli.app.main() so literal glob patterns pass through unchanged to spec ignore add and other pattern-taking commands.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Invoke Typer/Click with windows_expand_args=False in groundcontrol.cli.app.main() so literal glob patterns pass through unchanged to spec ignore add and other pattern-taking commands.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL invoke Typer/Click with windows_expand_args=False in groundcontrol.cli.app.main() so literal glob patterns pass through unchanged to spec ignore add and other pattern-taking commands..

## Scenarios

#### Scenario: Approved proposal: Disable Click windows_expand_args in spec CLI entrypoint
- **GIVEN** On Windows, Click defaults to windows_expand_args=True so 'spec ignore add --pattern src/.../**' expands the glob into matching file paths before Typer parses options, failing with 'Got unexpected extra argument(s)'.
- **WHEN** the behavior described by 'Disable Click windows_expand_args in spec CLI entrypoint' is executed
- **THEN** Invoke Typer/Click with windows_expand_args=False in groundcontrol.cli.app.main() so literal glob patterns pass through unchanged to spec ignore add and other pattern-taking commands.

## Code Bindings

- `B356` → `groundcontrol.cli.app.main` in `src/groundcontrol/cli/app.py` (`resolved`)

## Outgoing Relations

- `parent_of` → [S057 — Route console scripts through main() so S055 takes effect](../entities/s057-route-console-scripts-through-main-so-s055-takes-effect.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM008 — Machine-First CLI Envelope & Exit Code Soundness Theorem](../concepts/thm008-machine-first-cli-envelope-exit-code-soundness-theorem.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
