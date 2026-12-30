---
id: S063
kind: spec
category: entities
scope: groundcontrol.skills
revision: 1
status: active
effective_policy: mutable
policy_source: S063
---

# S063 — Skill library management from the dashboard

Let the user create, import, edit, delete and restore the agent skills of a project from one page, without losing or executing any file.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.skills` | **Effective Policy:** `mutable` (from `S063`)


**Chapters**

- L47-49 ~77 tok Requirement: R01 (`ubiquitous`) — The Skills page and its service SHALL list every folder with a SKILL.md under…
- L51-53 ~76 tok Requirement: R02 (`ubiquitous`) — A created, edited or imported skill MUST have a name of 1 to 64 lowercase letters, digits…
- L55-57 ~41 tok Requirement: R03 (`unwanted`) — IF a folder with the same name already exists in the destination, THEN create, install…
- L59-61 ~42 tok Requirement: R04 (`unwanted`) — IF the files of a skill differ from the version that the user saw, THEN edit, restore and…
- L63-65 ~51 tok Requirement: R05 (`event_driven`) — WHEN a skill is edited, the service SHALL store the given SKILL.md text, including…
- L67-69 ~37 tok Requirement: R06 (`event_driven`) — WHEN a skill is deleted after confirmation, the service SHALL remove its whole folder in…
- L71-73 ~59 tok Requirement: R07 (`event_driven`) — WHEN the user restores a modified bundled skill, the service SHALL rewrite only its…
- L75-77 ~57 tok Requirement: R08 (`event_driven`) — WHEN a SKILL.md or .zip file is chosen for import, the service SHALL show its name…
- L79-81 ~68 tok Requirement: R09 (`unwanted`) — IF an archive holds no skill or more than one, unsafe or ambiguous paths, links…
- L83-85 ~41 tok Requirement: R10 (`unwanted`) — IF a skill path is reached through a symbolic link or junction, or leaves the skills…
- L87-89 ~33 tok Requirement: R11 (`ubiquitous`) — Changes to skills SHALL refresh open dashboard pages and SHALL NOT change the semantic…
- L91-93 ~34 tok Requirement: R12 (`state_driven`) — WHILE the dashboard is read-only, every operation of the Skills page that writes SHALL be…
- L95-97 ~46 tok Requirement: R13 (`state_driven`) — WHILE AGENTS.md is managed by GroundControl and its skill table is outdated, the Skills…
- L101-104 ~69 tok Scenario: List both destinations — GIVEN a custom skill in .agents/skills and a modified bundled skill in .claude/skills
- L106-109 ~56 tok Scenario: Create a skill — GIVEN no folder named release-notes in .agents/skills
- L111-114 ~58 tok Scenario: Name conflict — GIVEN an installed skill named release-notes
- L116-119 ~49 tok Scenario: Stale version — GIVEN a skill that changed on disk after the user opened it
- L121-124 ~50 tok Scenario: Import an archive — GIVEN a .zip with one skill and a script
- L126-129 ~48 tok Scenario: Unsafe archive — GIVEN a .zip with an entry outside its folder
- L131-134 ~42 tok Scenario: Delete one copy — GIVEN the same skill in both destinations
- L136-139 ~55 tok Scenario: Restore a bundled skill — GIVEN a bundled skill with a modified SKILL.md and an extra file
- L141-144 ~42 tok Scenario: Read-only dashboard — GIVEN a dashboard started with --read-only

## Requirements

### Requirement: R01 (`ubiquitous`)

The Skills page and its service SHALL list every folder with a SKILL.md under .agents/skills and .claude/skills, naming its destination, its origin (custom, bundled or modified bundled) and its validation problems, and SHALL list the bundled skills that are not installed.

### Requirement: R02 (`ubiquitous`)

A created, edited or imported skill MUST have a name of 1 to 64 lowercase letters, digits and single inner hyphens that equals its folder name, a description of 1 to 1024 characters and nonblank instructions. An invalid skill MUST be rejected without writing anything.

### Requirement: R03 (`unwanted`)

IF a folder with the same name already exists in the destination, THEN create, install and import SHALL fail and leave it unchanged.

### Requirement: R04 (`unwanted`)

IF the files of a skill differ from the version that the user saw, THEN edit, restore and delete SHALL write nothing and ask to reload.

### Requirement: R05 (`event_driven`)

WHEN a skill is edited, the service SHALL store the given SKILL.md text, including unknown frontmatter fields, and SHALL NOT change its name or its supporting files.

### Requirement: R06 (`event_driven`)

WHEN a skill is deleted after confirmation, the service SHALL remove its whole folder in that destination only.

### Requirement: R07 (`event_driven`)

WHEN the user restores a modified bundled skill, the service SHALL rewrite only its SKILL.md. It SHALL NOT overwrite a custom skill that uses a bundled name, and SHALL NOT write the package templates.

### Requirement: R08 (`event_driven`)

WHEN a SKILL.md or .zip file is chosen for import, the service SHALL show its name, description, instructions and files before anything is installed, and SHALL NOT execute any imported file.

### Requirement: R09 (`unwanted`)

IF an archive holds no skill or more than one, unsafe or ambiguous paths, links, encrypted entries, more than 200 files or more than 10 MB of extracted data, THEN the service SHALL reject all of it and leave no file in the skills folders.

### Requirement: R10 (`unwanted`)

IF a skill path is reached through a symbolic link or junction, or leaves the skills folder, THEN the service SHALL NOT write to it.

### Requirement: R11 (`ubiquitous`)

Changes to skills SHALL refresh open dashboard pages and SHALL NOT change the semantic snapshot.

### Requirement: R12 (`state_driven`)

WHILE the dashboard is read-only, every operation of the Skills page that writes SHALL be disabled.

### Requirement: R13 (`state_driven`)

WHILE AGENTS.md is managed by GroundControl and its skill table is outdated, the Skills page SHALL say so and link to the page that regenerates it.

## Scenarios

#### Scenario: List both destinations
- **GIVEN** a custom skill in .agents/skills and a modified bundled skill in .claude/skills
- **WHEN** the Skills page opens
- **THEN** both are listed with their destination and origin, and the missing bundled skills are listed separately

#### Scenario: Create a skill
- **GIVEN** no folder named release-notes in .agents/skills
- **WHEN** the user saves a valid name, description and instructions
- **THEN** release-notes/SKILL.md exists and its detail page opens

#### Scenario: Name conflict
- **GIVEN** an installed skill named release-notes
- **WHEN** a skill with the same name is created or imported in the same destination
- **THEN** the operation fails and the installed files are unchanged

#### Scenario: Stale version
- **GIVEN** a skill that changed on disk after the user opened it
- **WHEN** the user saves or deletes it
- **THEN** nothing is written and the user is asked to reload

#### Scenario: Import an archive
- **GIVEN** a .zip with one skill and a script
- **WHEN** the user confirms the preview
- **THEN** all its files are installed with the same content and none is executed

#### Scenario: Unsafe archive
- **GIVEN** a .zip with an entry outside its folder
- **WHEN** the user chooses it
- **THEN** the whole archive is rejected with the reason and nothing is installed

#### Scenario: Delete one copy
- **GIVEN** the same skill in both destinations
- **WHEN** the user confirms the deletion of one copy
- **THEN** only that folder is removed

#### Scenario: Restore a bundled skill
- **GIVEN** a bundled skill with a modified SKILL.md and an extra file
- **WHEN** the user restores it
- **THEN** SKILL.md equals the bundled version and the extra file is unchanged

#### Scenario: Read-only dashboard
- **GIVEN** a dashboard started with --read-only
- **WHEN** the Skills page opens
- **THEN** skills can be read and no write is accepted

## Code Bindings

- `B391` → `groundcontrol.services.skill_library.is_windows_device` in `src/groundcontrol/services/skill_library.py` (`resolved`)
- `B392` → `groundcontrol.services.skill_library.name_problem` in `src/groundcontrol/services/skill_library.py` (`resolved`)
- `B393` → `groundcontrol.services.skill_library.description_problem` in `src/groundcontrol/services/skill_library.py` (`resolved`)
- `B394` → `groundcontrol.services.skill_library.instructions_problem` in `src/groundcontrol/services/skill_library.py` (`resolved`)
- `B395` → `groundcontrol.services.skill_library.skill_problems` in `src/groundcontrol/services/skill_library.py` (`resolved`)
- `B396` → `groundcontrol.services.skill_library.compose_skill` in `src/groundcontrol/services/skill_library.py` (`resolved`)
- `B397` → `groundcontrol.services.skill_library.SkillLibraryService` in `src/groundcontrol/services/skill_library.py` (`resolved`)
- `B398` → `groundcontrol.services.skill_import.SkillPackage` in `src/groundcontrol/services/skill_import.py` (`resolved`)
- `B399` → `groundcontrol.services.skill_import.read_skill_upload` in `src/groundcontrol/services/skill_import.py` (`resolved`)
- `B407` → `groundcontrol.dashboard.pages.skills.register_skills_pages` in `src/groundcontrol/dashboard/pages/skills.py` (`resolved`)
- `B408` → `src/groundcontrol/dashboard/assets/css/skills.css` in `src/groundcontrol/dashboard/assets/css/skills.css` (`resolved`)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM078 — Rejected skill writes change nothing](../concepts/thm078-rejected-skill-writes-change-nothing.md) (`formalizes`)
- [THM079 — A skill write leaves all other skills unchanged](../concepts/thm079-a-skill-write-leaves-all-other-skills-unchanged.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
