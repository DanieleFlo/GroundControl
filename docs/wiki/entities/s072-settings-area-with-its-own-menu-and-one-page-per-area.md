---
id: S072
kind: spec
category: entities
scope: groundcontrol.dashboard.settings
revision: 1
status: active
effective_policy: mutable
policy_source: DOM003
---

# S072 — Settings area with its own menu and one page per area

Give the settings an own menu and one page for each area, so that the user always knows what a setting affects, whether it is personal or belongs to the project, and whether it was saved.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dashboard.settings` | **Effective Policy:** `mutable` (from `DOM003`)


**Chapters**

- L50-52 ~26 tok Constraints — Pages call only public service methods; validation and storage are in the service layer.
- L56-58 ~75 tok Requirement: R01 (`state_driven`) — WHILE a settings page is open, the left menu SHALL show the settings pages in place of…
- L60-62 ~43 tok Requirement: R02 (`ubiquitous`) — The settings menu SHALL offer a way back to the page the user came from, or to Overview…
- L64-66 ~112 tok Requirement: R03 (`ubiquitous`) — The settings SHALL be divided into Appearance (/settings/appearance), Default views…
- L68-70 ~67 tok Requirement: R04 (`ubiquitous`) — Every preference and every key of the project configuration MUST be on exactly one…
- L72-74 ~46 tok Requirement: R05 (`state_driven`) — WHILE the viewport is too narrow for the menu, the name of the current page SHALL be…
- L76-78 ~61 tok Requirement: R06 (`ubiquitous`) — Default views SHALL group each choice under the page it affects, with a link to that…
- L80-82 ~53 tok Requirement: R07 (`event_driven`) — WHEN the user changes a personal choice, the page SHALL store it and confirm it. IF…
- L84-86 ~65 tok Requirement: R08 (`ubiquitous`) — Agent prompts SHALL keep an edited prompt as a draft until the user saves or cancels it…
- L88-90 ~58 tok Requirement: R09 (`unwanted`) — IF a prompt lacks a placeholder of its default or contains an unknown one, THEN the page…
- L92-94 ~66 tok Requirement: R10 (`ubiquitous`) — Project pages SHALL show each value in words, with its effect and one place where it is…
- L96-98 ~93 tok Requirement: R11 (`event_driven`) — WHEN the user changes a project setting in its row, the service SHALL validate and store…
- L100-102 ~52 tok Requirement: R12 (`unwanted`) — IF a change makes a check or an approval rule weaker, THEN the page SHALL say what will…
- L104-106 ~45 tok Requirement: R13 (`unwanted`) — IF a new value is invalid, or the stored value changed after the user started to edit it…
- L108-110 ~44 tok Requirement: R14 (`state_driven`) — WHILE the dashboard is read-only, project settings SHALL be readable and their controls…
- L112-114 ~53 tok Requirement: R15 (`ubiquitous`) — The format version SHALL be read-only. The complexity limit SHALL be changed only on…
- L116-118 ~36 tok Requirement: R16 (`ubiquitous`) — Semantic search SHALL say whether search by meaning is available and, if not, why. It…
- L120-122 ~58 tok Requirement: R17 (`event_driven`) — WHEN preferences or the project configuration change elsewhere, the open settings page…
- L126-129 ~61 tok Scenario: Enter and leave Settings — GIVEN the user is reading a Todo
- L131-134 ~63 tok Scenario: Choose how edits are shown — GIVEN an approval request with an edited requirement
- L136-139 ~56 tok Scenario: Edit an agent prompt — GIVEN a Todo without a plan
- L141-144 ~57 tok Scenario: Edit a value in its row — GIVEN a test time limit of 300 seconds
- L146-149 ~53 tok Scenario: Make a check weaker — GIVEN Lean proofs are required
- L151-154 ~60 tok Scenario: Someone else changed the value — GIVEN the user is editing the test command
- L156-159 ~47 tok Scenario: Find why semantic search is off — GIVEN no embedding key is set
- L161-163 ~40 tok Assumptions — The person who changes a project setting in the dashboard is the person who decides about…
- L165-169 ~49 tok Out Of Scope — A CLI command for these settings, which would give agents a way to relax their own checks.

## Constraints

- Pages call only public service methods; validation and storage are in the service layer.

## Requirements

### Requirement: R01 (`state_driven`)

WHILE a settings page is open, the left menu SHALL show the settings pages in place of the dashboard pages, in a personal group (saved on this computer) and a project group (shared through Git), with the current page marked. No other route SHALL change the menu.

### Requirement: R02 (`ubiquitous`)

The settings menu SHALL offer a way back to the page the user came from, or to Overview, and SHALL show the number of pending approvals.

### Requirement: R03 (`ubiquitous`)

The settings SHALL be divided into Appearance (`/settings/appearance`), Default views (`/settings/views`), Agent prompts (`/settings/prompts`), General (`/settings/general`), Verification & coverage (`/settings/verification`), Governance (`/settings/governance`) and Semantic search (`/settings/search`). Each address SHALL work after a reload and with the browser history, and `/settings` SHALL open Appearance.

### Requirement: R04 (`ubiquitous`)

Every preference and every key of the project configuration MUST be on exactly one settings page, except the favorite flows, which are chosen on `/flows`. IF a new one has no page, THEN the application tests SHALL fail and name it.

### Requirement: R05 (`state_driven`)

WHILE the viewport is too narrow for the menu, the name of the current page SHALL be visible and the navigation toggle SHALL open the settings menu.

### Requirement: R06 (`ubiquitous`)

Default views SHALL group each choice under the page it affects, with a link to that page, SHALL show an example of how edits appear in approvals, and SHALL say when a search mode needs a key that is not set.

### Requirement: R07 (`event_driven`)

WHEN the user changes a personal choice, the page SHALL store it and confirm it. IF storing fails, THEN the control SHALL return to the stored value and the page SHALL say why.

### Requirement: R08 (`ubiquitous`)

Agent prompts SHALL keep an edited prompt as a draft until the user saves or cancels it, SHALL show the text that the copy button will give, SHALL mark a prompt that differs from its default, and SHALL reset each prompt alone.

### Requirement: R09 (`unwanted`)

IF a prompt lacks a placeholder of its default or contains an unknown one, THEN the page SHALL name it and still allow saving. IF the user leaves with an unsaved draft, THEN the page SHALL ask first.

### Requirement: R10 (`ubiquitous`)

Project pages SHALL show each value in words, with its effect and one place where it is changed, and MUST NOT require raw JSON or internal names to understand it. The names used in the configuration file SHALL be shown on request.

### Requirement: R11 (`event_driven`)

WHEN the user changes a project setting in its row, the service SHALL validate and store it, and the page SHALL say that `spec run` is needed again and offer to undo the changes made since the page was opened. A setting with two values SHALL be a switch; any other SHALL open its field in place, where Enter saves and Escape cancels.

### Requirement: R12 (`unwanted`)

IF a change makes a check or an approval rule weaker, THEN the page SHALL say what will no longer be checked or asked, and the service MUST NOT store it without a confirmation.

### Requirement: R13 (`unwanted`)

IF a new value is invalid, or the stored value changed after the user started to edit it, THEN nothing SHALL be stored and the page SHALL say why.

### Requirement: R14 (`state_driven`)

WHILE the dashboard is read-only, project settings SHALL be readable and their controls disabled, and personal settings SHALL stay usable.

### Requirement: R15 (`ubiquitous`)

The format version SHALL be read-only. The complexity limit SHALL be changed only on `/complexity` and exclusions only on `/exclusions`; the settings pages SHALL link to them.

### Requirement: R16 (`ubiquitous`)

Semantic search SHALL say whether search by meaning is available and, if not, why. It MUST NOT show the key.

### Requirement: R17 (`event_driven`)

WHEN preferences or the project configuration change elsewhere, the open settings page SHALL show the new values without a reload and MUST NOT change a draft, an open field or the scroll position.

## Scenarios

#### Scenario: Enter and leave Settings
- **GIVEN** the user is reading a Todo
- **WHEN** the user opens Settings and then goes back
- **THEN** the left menu shows only settings pages while Settings is open, and the way back returns to the Todo

#### Scenario: Choose how edits are shown
- **GIVEN** an approval request with an edited requirement
- **WHEN** the user chooses Before and after in Default views
- **THEN** the example changes at once and the request opens with both versions side by side

#### Scenario: Edit an agent prompt
- **GIVEN** a Todo without a plan
- **WHEN** the user edits the Create plan prompt, saves it and copies it from the Todo
- **THEN** the copied text equals the one shown on the settings page

#### Scenario: Edit a value in its row
- **GIVEN** a test time limit of 300 seconds
- **WHEN** the user opens the field, enters 600 and presses Enter
- **THEN** 600 seconds is stored and the page says that spec run is needed again

#### Scenario: Make a check weaker
- **GIVEN** Lean proofs are required
- **WHEN** the user turns the switch off and then keeps the check
- **THEN** the page explained the effect and the configuration is unchanged

#### Scenario: Someone else changed the value
- **GIVEN** the user is editing the test command
- **WHEN** an agent changes it in the configuration file and the user saves
- **THEN** nothing is overwritten and the page shows the current value

#### Scenario: Find why semantic search is off
- **GIVEN** no embedding key is set
- **WHEN** the user opens Semantic search
- **THEN** the page names the missing key and never shows a key

## Assumptions

- The person who changes a project setting in the dashboard is the person who decides about it, as for the complexity limit and exclusion rules.

## Out Of Scope

- A CLI command for these settings, which would give agents a way to relax their own checks.
- Moving existing files when a folder setting changes.
- Languages other than English.

## Code Bindings

- `B483` → `register_settings_page` in `src/groundcontrol/dashboard/pages/settings.py` (`resolved`)
- `B484` → `groundcontrol.config.locales.settings.SettingKind` in `src/groundcontrol/config/locales/settings.py` (`resolved`)
- `B485` → `groundcontrol.config.locales.settings.ProjectSetting` in `src/groundcontrol/config/locales/settings.py` (`resolved`)
- `B486` → `groundcontrol.config.locales.settings.SettingsSection` in `src/groundcontrol/config/locales/settings.py` (`resolved`)
- `B487` → `groundcontrol.config.locales.settings.SettingsPage` in `src/groundcontrol/config/locales/settings.py` (`resolved`)
- `B488` → `groundcontrol.dashboard.components.setting_rows.page_heading` in `src/groundcontrol/dashboard/components/setting_rows.py` (`resolved`)
- `B489` → `groundcontrol.dashboard.components.setting_rows.settings_card` in `src/groundcontrol/dashboard/components/setting_rows.py` (`resolved`)
- `B490` → `groundcontrol.dashboard.components.setting_rows.setting_text` in `src/groundcontrol/dashboard/components/setting_rows.py` (`resolved`)
- `B491` → `groundcontrol.dashboard.components.setting_rows.link_icon` in `src/groundcontrol/dashboard/components/setting_rows.py` (`resolved`)
- `B492` → `groundcontrol.dashboard.components.setting_rows.store_preference` in `src/groundcontrol/dashboard/components/setting_rows.py` (`resolved`)
- `B493` → `groundcontrol.dashboard.components.setting_rows.follow_preferences` in `src/groundcontrol/dashboard/components/setting_rows.py` (`resolved`)
- `B494` → `groundcontrol.dashboard.pages.settings_personal.render_appearance` in `src/groundcontrol/dashboard/pages/settings_personal.py` (`resolved`)
- `B495` → `groundcontrol.dashboard.pages.settings_personal.render_views` in `src/groundcontrol/dashboard/pages/settings_personal.py` (`resolved`)
- `B496` → `groundcontrol.dashboard.pages.settings_project.ProjectSettings` in `src/groundcontrol/dashboard/pages/settings_project.py` (`resolved`)
- `B497` → `groundcontrol.dashboard.pages.settings_prompts.render_prompts` in `src/groundcontrol/dashboard/pages/settings_prompts.py` (`resolved`)
- `B498` → `groundcontrol.services.preferences.prompt_problem` in `src/groundcontrol/services/preferences.py` (`resolved`)
- `B499` → `groundcontrol.services.preferences.prompt_warnings` in `src/groundcontrol/services/preferences.py` (`resolved`)
- `B500` → `groundcontrol.services.preferences.fill_prompt` in `src/groundcontrol/services/preferences.py` (`resolved`)
- `B501` → `groundcontrol.services.project_settings.SettingError` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B502` → `groundcontrol.services.project_settings.StaleSettingError` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B503` → `groundcontrol.services.project_settings.WeakerSettingError` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B504` → `groundcontrol.services.project_settings.SettingChange` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B505` → `groundcontrol.services.project_settings.setting_value` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B506` → `groundcontrol.services.project_settings.setting_words` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B507` → `groundcontrol.services.project_settings.setting_entry` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B508` → `groundcontrol.services.project_settings.parse_setting` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B509` → `groundcontrol.services.project_settings.change_project_settings` in `src/groundcontrol/services/project_settings.py` (`resolved`)
- `B510` → `src/groundcontrol/dashboard/assets/css/settings.css` in `src/groundcontrol/dashboard/assets/css/settings.css` (`resolved`)

## Outgoing Relations

- `refines` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [S021 — Persistent Frontend User Preferences Across Sessions](../entities/s021-persistent-frontend-user-preferences-across-sessions.md) (`constrains`)
- [FM012 — GroundControl.Settings Formal Model](../entities/fm012-groundcontrol-settings-formal-model.md) (`formalizes`)
- [THM093 — Every setting is on exactly one page](../concepts/thm093-every-setting-is-on-exactly-one-page.md) (`formalizes`)
- [THM094 — Setting changes respect the project](../concepts/thm094-setting-changes-respect-the-project.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
