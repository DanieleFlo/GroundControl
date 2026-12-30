---
id: S028
kind: contract
category: entities
scope: groundcontrol.skills
revision: 5
status: active
effective_policy: mutable
policy_source: S028
---

# S028 — Single-Command Non-Destructive Project Init, Bundled Agent Skills, and AGENTS.md Skill Discovery

Bootstrap a complete GroundControl workspace in one command (groundcontrol init / spec init) with .spec/ storage, base LLM Wiki docs, bundled core agent skills (.agents/skills/ and optional .claude/skills/), AGENTS.md skill index, and strict non-destructive per-file conflict warnings with actionable remediation commands.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `5`
- **Scope:** `groundcontrol.skills` | **Effective Policy:** `mutable` (from `S028`)


**Chapters**

- L30-32 ~36 tok Inputs — project_root: Path, init options (name, description, default_policy, agents_mode…
- L34-36 ~37 tok Outputs — Structured JSON init/skills report with created/replaced/skipped artifacts and per-file…
- L38-40 ~14 tok Preconditions — project_root is a writable directory
- L42-44 ~44 tok Postconditions — Under default warn mode, every pre-existing target file remains byte-for-byte unchanged…
- L46-48 ~26 tok Errors — INVALID_CONFLICT_MODE: unsupported conflict or skills target mode rejected with exit code…
- L50-74 ~369 tok Requirements — The package SHALL expose both groundcontrol and spec CLI entry points invoking the same…
- L76-96 ~370 tok Scenarios — GIVEN an empty project directory without .spec/, docs/, .agents/skills/, or AGENTS.md

## Inputs

- project_root: Path, init options (name, description, default_policy, agents_mode, docs_mode, skills_target, skills_mode, config_mode)

## Outputs

- Structured JSON init/skills report with created/replaced/skipped artifacts and per-file conflict warnings containing suggested_commands

## Preconditions

- project_root is a writable directory

## Postconditions

- Under default warn mode, every pre-existing target file remains byte-for-byte unchanged and emits a dedicated warning with at least one remediation command

## Errors

- INVALID_CONFLICT_MODE: unsupported conflict or skills target mode rejected with exit code 2

## Requirements

### Requirement: R01 (`ubiquitous`)

The package SHALL expose both groundcontrol and spec CLI entry points invoking the same machine-first Typer application.

### Requirement: R02 (`event_driven`)

WHEN groundcontrol init runs on a repository, the system SHALL bootstrap .spec/ storage, default workflows, base LLM Wiki directories and index/log files, bundled core agent skills, and AGENTS.md referencing all discovered skills.

### Requirement: R03 (`unwanted`)

IF any target file already exists during init under the default conflict mode, THEN the system SHALL NOT overwrite that file and SHALL emit a per-file structured warning containing explicit remediation commands (such as --agents-mode append, --agents-mode replace, or --skills-mode replace).

### Requirement: R04 (`optional`)

WHERE --skills-target claude or --skills-target all is specified, the system SHALL materialize bundled core skills into .claude/skills/ in addition to or instead of .agents/skills/ while never overwriting non-managed custom user skills.

### Requirement: R05 (`ubiquitous`)

The rendered AGENTS.md and spec bootstrap output SHALL list all discovered workspace agent skills with their relative paths and activation triggers.

### Requirement: R06 (`event_driven`)

WHEN initializing a consumer project, GroundControl SHALL install usage guidance and portable workflow defaults without requiring the development paths, instructions or test policy of GroundControl itself.

## Scenarios

#### Scenario: Fresh project single-command init
- **GIVEN** an empty project directory without .spec/, docs/, .agents/skills/, or AGENTS.md
- **WHEN** groundcontrol init is executed with default options
- **THEN** .spec/config.json, default workflows, base docs/ wiki files, all bundled core skills including groundcontrol-todos under .agents/skills/, and AGENTS.md listing every skill path are created with zero warnings

#### Scenario: Pre-existing AGENTS.md and skill files protected
- **GIVEN** a project directory that already contains AGENTS.md and one or more skill files
- **WHEN** groundcontrol init is executed with default warn conflict mode
- **THEN** no existing file is overwritten and warnings contains one structured entry per existing file with actionable append/replace/sync command suggestions

#### Scenario: Append mode preserves existing AGENTS.md
- **GIVEN** a project with an existing custom AGENTS.md
- **WHEN** groundcontrol init --agents-mode append is executed
- **THEN** existing custom content is preserved verbatim and the GroundControl protocol section is appended cleanly with idempotent markers

#### Scenario: Independent consumer project
- **GIVEN** An unrelated project with its own code and tests
- **WHEN** The user installs the main distribution and initializes that project
- **THEN** The generated guidance uses project settings and includes no GroundControl development tasks, specifications or dashboard development skill.

## Code Bindings

- `B221` → `groundcontrol.cli.commands.skills.skills_list` in `src/groundcontrol/cli/commands/skills.py` (`resolved`)
- `B222` → `groundcontrol.cli.commands.skills.skills_sync` in `src/groundcontrol/cli/commands/skills.py` (`resolved`)
- `B223` → `groundcontrol.services.skills.SkillTarget` in `src/groundcontrol/services/skills.py` (`resolved`)
- `B224` → `groundcontrol.services.skills.ConflictMode` in `src/groundcontrol/services/skills.py` (`resolved`)
- `B225` → `groundcontrol.services.skills.make_conflict_warning` in `src/groundcontrol/services/skills.py` (`resolved`)
- `B226` → `groundcontrol.services.skills.parse_skill_frontmatter` in `src/groundcontrol/services/skills.py` (`resolved`)
- `B227` → `groundcontrol.services.skills.SkillService` in `src/groundcontrol/services/skills.py` (`resolved`)
- `B400` → `groundcontrol.services.skills.split_skill` in `src/groundcontrol/services/skills.py` (`resolved`)
- `B417` → `groundcontrol.services.project_init.ProjectInitializer` in `src/groundcontrol/services/project_init.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM004 — CLI & Agent Protocol](../entities/dom004-cli-agent-protocol.md) (`parent_of`)
- [THM028 — Non-Destructive Single-Command Init and Agent Skill Conflict Safety Theorem](../concepts/thm028-non-destructive-single-command-init-and-agent-skill-conflict-saf.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
