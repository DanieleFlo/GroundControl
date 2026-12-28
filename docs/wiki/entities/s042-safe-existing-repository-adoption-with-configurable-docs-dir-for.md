---
id: S042
kind: spec
category: entities
scope: groundcontrol.cli
revision: 1
status: active
effective_policy: mutable
policy_source: S042
snapshot: 3db7ac0ccd86
---

# S042 — Safe existing-repository adoption with configurable docs_dir, formal_dir, and AGENTS.md protection

Allow existing repositories to initialize GroundControl into custom docs and formal directories while preserving manually managed AGENTS.md across CLI and dashboard wiki compilation.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.cli` | **Effective Policy:** `mutable` (from `S042`)

## Purpose

Allow existing repositories to initialize GroundControl into custom docs and formal directories while preserving manually managed AGENTS.md across CLI and dashboard wiki compilation.


## Requirements

### Requirement: R01 (`event_driven`)

WHEN spec init is invoked with --docs-dir or --formal-dir, the system SHALL persist those validated paths in ProjectConfig before generating base wiki files.

### Requirement: R02 (`ubiquitous`)

The repository markdown discovery service SHALL scan configured cfg.docs_dir rather than a hardcoded docs directory.

### Requirement: R03 (`state_driven`)

WHILE ProjectConfig.manage_agents_md is false, spec wiki compile and the dashboard /docs compile action SHALL preserve existing AGENTS.md untouched unless explicitly overridden.

## Scenarios

#### Scenario: Custom docs directory with protected AGENTS.md
- **GIVEN** an existing repository has docs/INDEX.md and a hand-written AGENTS.md
- **WHEN** spec init --docs-dir docs/groundcontrol --no-agents-md is executed followed by wiki compilation in CLI or dashboard
- **THEN** wiki files are created only under docs/groundcontrol, markdown discovery indexes docs/groundcontrol, and AGENTS.md remains untouched

## Code Bindings

- `B249` → `groundcontrol.cli.app.init` in `src/groundcontrol/cli/app.py` (`resolved`)
- `B250` → `groundcontrol.storage.repository.SpecRepository.list_markdown_docs` in `src/groundcontrol/storage/repository.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM004 — CLI & Agent Protocol](../entities/dom004-cli-agent-protocol.md) (`parent_of`)
- [THM042 — Protected AGENTS.md preservation under manage_agents_md](../concepts/thm042-protected-agents-md-preservation-under-manage-agents-md.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
