---
id: S021
kind: contract
category: entities
scope: groundcontrol.dashboard.preferences
revision: 8
status: active
effective_policy: approval_required
policy_source: S021
---

# S021 — Persistent Frontend User Preferences Across Sessions

Persist user-configured frontend viewing preferences (dark mode, diff viewer mode, search mode, report defaults, and editable Todo and Project Flow prompt templates) permanently across sessions without altering workspace snapshots.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `8`
- **Scope:** `groundcontrol.dashboard.preferences` | **Effective Policy:** `approval_required` (from `S021`)


**Chapters**

- L32-34 ~61 tok Inputs — Partial preference updates: dark_mode, diff_mode, diff_show_unchanged, search_mode…
- L36-38 ~23 tok Outputs — Persisted UiPreferences saved atomically to .spec/cache/ui_preferences.json
- L40-42 ~13 tok Preconditions — .spec/cache/ is writable locally.
- L44-47 ~51 tok Postconditions — Preferences survive browser close/reopen, route changes, and server restarts.
- L49-52 ~38 tok Errors — Corrupt or missing ui_preferences.json gracefully falls back to safe defaults
- L54-78 ~321 tok Requirements — Frontend preferences MUST persist atomically in .spec/cache/ui_preferences.json and MUST…
- L80-95 ~229 tok Scenarios — GIVEN Workspace snapshot is verified
- L97-99 ~21 tok Assumptions — Preferences are local per-machine view settings excluded from Git.
- L101-103 ~15 tok Out Of Scope — Syncing UI preferences across remote users.

## Inputs

- Partial preference updates: dark_mode, diff_mode, diff_show_unchanged, search_mode, report_view, report_format, todo_prompt_create, todo_prompt_modify, todo_prompt_implement, flow_prompt_sync, flow_prompt_create, flow_prompt_modify

## Outputs

- Persisted `UiPreferences` saved atomically to `.spec/cache/ui_preferences.json`

## Preconditions

- `.spec/cache/` is writable locally.

## Postconditions

- Preferences survive browser close/reopen, route changes, and server restarts.
- `compute_snapshot()` and `spec.lock` remain strictly invariant after any sequence of preference updates.

## Errors

- Corrupt or missing `ui_preferences.json` gracefully falls back to safe defaults
- An empty prompt template is rejected and nothing is stored

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Frontend preferences MUST persist atomically in `.spec/cache/ui_preferences.json` and MUST NOT mutate the authoritative workspace snapshot.

### Requirement: REQ-02 (`event_driven`)

When any dashboard page renders, `dark_mode` SHALL be applied server-side on initial render (`ui.dark_mode(value=prefs.dark_mode)`) to avoid theme flicker.

### Requirement: REQ-03 (`state_driven`)

While the dashboard runs in `--read-only` mode, viewing preferences SHALL remain usable.

### Requirement: REQ-04 (`ubiquitous`)

Frontend preferences SHALL persist three editable English Todo Agent Prompt templates (`todo_prompt_create`, `todo_prompt_modify`, `todo_prompt_implement`) and three Project Flow prompt templates (`flow_prompt_sync`, `flow_prompt_create`, `flow_prompt_modify`) with safe defaults and reset-to-defaults support for each template alone, without mutating the authoritative workspace snapshot.

### Requirement: REQ-05 (`unwanted`)

IF a prompt template is empty or contains only spaces, THEN the service MUST reject it and keep the stored template.

### Requirement: REQ-06 (`unwanted`)

IF an empty prompt template was stored by an earlier version, THEN every page SHALL show and copy the default of that same template.

## Scenarios

#### Scenario: Toggle dark mode without invalidating snapshot
- **GIVEN** Workspace snapshot is verified
- **WHEN** User toggles dark mode and switches search mode to `lexical`
- **THEN** Preferences persist across reload and `compute_snapshot()` returns the exact same digest

#### Scenario: Customize and reset Todo Agent Prompt templates
- **GIVEN** The user opens `/settings/prompts` on a verified workspace
- **WHEN** The user edits and saves the Todo Agent Prompt templates and later resets one of them
- **THEN** The customized templates and the one that was reset persist in `.spec/cache/ui_preferences.json`, are used by `/todos/{id}`, and `compute_snapshot()` remains identical

#### Scenario: Refuse an empty prompt
- **GIVEN** a customized Modify flow prompt
- **WHEN** an empty text is submitted for it
- **THEN** the update is rejected and the customized prompt is still stored and copied

## Assumptions

- Preferences are local per-machine view settings excluded from Git.

## Out Of Scope

- Syncing UI preferences across remote users.

## Code Bindings

- `B182` → `groundcontrol.ir.models.UiPreferences` in `src/groundcontrol/ir/models.py` (`resolved`)
- `B183` → `groundcontrol.services.engine.GroundControlEngine.update_ui_preferences` in `src/groundcontrol/services/engine.py` (`resolved`)

## Outgoing Relations

- `constrains` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (All dashboard pages honor persisted user preferences)
- `depends_on` → [S012 — EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing](../entities/s012-eu-accessibility-compliance-en-301-549-wcag-2-1-aa-and-automated.md) (Persisted dark_mode theme obeys EN 301 549 / WCAG 2.1 AA contrast)
- `constrains` → [S072 — Settings area with its own menu and one page per area](../entities/s072-settings-area-with-its-own-menu-and-one-page-per-area.md) (Personal settings follow the preference contract)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [THM021 — Persistent UI Preferences Snapshot Invariance Theorem](../concepts/thm021-persistent-ui-preferences-snapshot-invariance-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
