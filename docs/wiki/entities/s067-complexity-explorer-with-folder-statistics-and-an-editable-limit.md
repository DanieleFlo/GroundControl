---
id: S067
kind: spec
category: entities
scope: groundcontrol.dashboard.complexity
revision: 1
status: active
effective_policy: mutable
policy_source: DOM003
---

# S067 — Complexity explorer with folder statistics and an editable limit

Let the user find complex code from folder statistics before opening any folder, and change the complexity limit where its effect is visible.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dashboard.complexity` | **Effective Policy:** `mutable` (from `DOM003`)


**Chapters**

- L38-40 ~98 tok Requirement: R01 (`ubiquitous`) — The complexity report SHALL give for the project and for each folder the statistics of…
- L42-44 ~38 tok Requirement: R02 (`unwanted`) — IF a folder contains no measured file, THEN its statistics SHALL be reported as missing…
- L46-48 ~50 tok Requirement: R03 (`ubiquitous`) — The /complexity page SHALL show the statistics of a folder on its row while the folder is…
- L50-52 ~63 tok Requirement: R04 (`event_driven`) — WHEN the user opens a folder, the page SHALL show its subfolders and files with their…
- L54-56 ~58 tok Requirement: R05 (`ubiquitous`) — The page SHALL let the user filter by path, show only files above the limit, order by…
- L58-60 ~55 tok Requirement: R06 (`event_driven`) — WHEN the user saves a new limit on the page, the service SHALL store it in the project…
- L62-64 ~34 tok Requirement: R07 (`unwanted`) — IF the new limit is not a whole number of at least 1, THEN it MUST be rejected without…
- L66-68 ~37 tok Requirement: R08 (`state_driven`) — WHILE the user edits the limit, the page SHALL show how many files would be above it…
- L70-72 ~31 tok Requirement: R09 (`state_driven`) — WHILE the dashboard is read-only, the page SHALL show the limit and disable its change.
- L74-76 ~43 tok Requirement: R10 (`ubiquitous`) — A new limit SHALL apply to the change points of later verified runs and MUST NOT change…
- L78-93 ~148 tok Scenarios — GIVEN a folder with files in several subfolders
- L95-97 ~30 tok Assumptions — The user who changes the limit on the page is the person who decides about it, as for…
- L99-103 ~28 tok Out Of Scope — Changing the formula of the score.

## Requirements

### Requirement: R01 (`ubiquitous`)

The complexity report SHALL give for the project and for each folder the statistics of all measured files at any depth inside it: count, mean, population standard deviation, median, minimum, maximum and number of files above the limit, plus the number of files that could not be measured. They MUST be computed from exact scores and rounded only for display.

### Requirement: R02 (`unwanted`)

IF a folder contains no measured file, THEN its statistics SHALL be reported as missing and MUST NOT be shown as zero.

### Requirement: R03 (`ubiquitous`)

The `/complexity` page SHALL show the statistics of a folder on its row while the folder is closed, and SHALL join folders that contain only one folder into one row.

### Requirement: R04 (`event_driven`)

WHEN the user opens a folder, the page SHALL show its subfolders and files with their exact scores, metrics or reason for a missing score. Open folders SHALL stay open when the data, the order or the limit changes.

### Requirement: R05 (`ubiquitous`)

The page SHALL let the user filter by path, show only files above the limit, order by name or by any statistic, and open or close all folders. Filtering MUST NOT change the statistics of a folder.

### Requirement: R06 (`event_driven`)

WHEN the user saves a new limit on the page, the service SHALL store it in the project configuration, and the page SHALL show the new results and say that `spec run` is needed again.

### Requirement: R07 (`unwanted`)

IF the new limit is not a whole number of at least 1, THEN it MUST be rejected without saving anything.

### Requirement: R08 (`state_driven`)

WHILE the user edits the limit, the page SHALL show how many files would be above it before anything is saved.

### Requirement: R09 (`state_driven`)

WHILE the dashboard is read-only, the page SHALL show the limit and disable its change.

### Requirement: R10 (`ubiquitous`)

A new limit SHALL apply to the change points of later verified runs and MUST NOT change the points already recorded for audit reminders.

## Scenarios

#### Scenario: Statistics of a closed folder
- **GIVEN** a folder with files in several subfolders
- **WHEN** the page opens
- **THEN** the row of the folder shows the statistics of all those files

#### Scenario: Lower the limit
- **GIVEN** a limit of 85 and a file with a score of 80.88
- **WHEN** the user enters 80
- **THEN** the page says that one file would be above the limit, and saving marks that file and its folders

#### Scenario: Invalid limit
- **GIVEN** a limit of 85
- **WHEN** the user saves 0 or 1.5
- **THEN** the page explains the error and the limit stays 85

## Assumptions

- The user who changes the limit on the page is the person who decides about it, as for exclusion rules.

## Out Of Scope

- Changing the formula of the score.
- Limits for single folders.
- A CLI command for the limit.

## Code Bindings

- `B411` → `groundcontrol.services.complexity.complexity_report` in `src/groundcontrol/services/complexity.py` (`resolved`)
- `B412` → `groundcontrol.services.complexity.files_above` in `src/groundcontrol/services/complexity.py` (`resolved`)
- `B413` → `groundcontrol.services.complexity.limit_problem` in `src/groundcontrol/services/complexity.py` (`resolved`)
- `B414` → `groundcontrol.services.complexity.set_complexity_limit` in `src/groundcontrol/services/complexity.py` (`resolved`)
- `B415` → `groundcontrol.dashboard.pages.complexity.register_complexity_page` in `src/groundcontrol/dashboard/pages/complexity.py` (`resolved`)
- `B416` → `src/groundcontrol/dashboard/assets/css/complexity.css` in `src/groundcontrol/dashboard/assets/css/complexity.css` (`resolved`)

## Outgoing Relations

- `refines` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM086 — A folder adds up the files above the limit of its parts, and a higher limit never adds one](../concepts/thm086-a-folder-adds-up-the-files-above-the-limit-of-its-parts-and-a-hi.md) (`formalizes`)
- [THM087 — The mean of a folder lies between its minimum and maximum](../concepts/thm087-the-mean-of-a-folder-lies-between-its-minimum-and-maximum.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
