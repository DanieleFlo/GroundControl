---
id: S064
kind: spec
category: entities
scope: groundcontrol.dashboard.actions
revision: 2
status: active
effective_policy: mutable
policy_source: S064
snapshot: 462c410ed49d
---

# S064 — One catalog, style and behavior for dashboard actions

Give every dashboard action one look and one behavior, chosen by what the action does and never by the page that shows it.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.dashboard.actions` | **Effective Policy:** `mutable` (from `S064`)

## Purpose

Give every dashboard action one look and one behavior, chosen by what the action does and never by the page that shows it.


## Requirements

### Requirement: R01 (`ubiquitous`)

The dashboard SHALL have one closed catalog of action kinds (such as copy, retry, create, save, delete, cancel). Each kind MUST define exactly one role, one icon, one default English label and whether it changes data.

### Requirement: R02 (`ubiquitous`)

Each role (primary, secondary, quiet, danger) SHALL have exactly one style, defined once in the shared stylesheet with semantic tokens and used by both NiceGUI and JavaScript buttons. Icon-only tool buttons SHALL have the same size and shape.

### Requirement: R03 (`ubiquitous`)

Two buttons that perform the same kind of action SHALL have the same style and icon on every page. A label MAY name the object, as in `Delete Flow`.

### Requirement: R04 (`ubiquitous`)

Two different action kinds MUST NOT share an icon, and only kinds that remove or refuse something SHALL use the danger role.

### Requirement: R05 (`state_driven`)

WHILE the dashboard is read-only, every action that changes project data SHALL be disabled with the same explanation or hidden, and every other action, including a change of interface preferences, SHALL stay enabled.

### Requirement: R06 (`ubiquitous`)

Dashboard buttons MUST be created with the shared control in Python (`action_button`) or in JavaScript (`ActionButton`), and both MUST read the same catalog. A page MUST NOT define its own button style, and a tool button MUST NOT use the icon of a catalog action.

### Requirement: R07 (`unwanted`)

IF a dashboard file contains a button outside the shared control that is not one of the controls excluded by name, THEN the application tests SHALL fail and name the file.

### Requirement: R08 (`optional`)

WHERE a button shows only an icon, it SHALL have an accessible name and a tooltip equal to its label.

### Requirement: R09 (`optional`)

WHERE a button copies a prompt for an agent, it SHALL have the style of the copy action and MAY show the icon of that prompt, so that prompts next to each other can be told apart.

## Scenarios

#### Scenario: Same function on two pages
- **GIVEN** two pages that both let the user copy an ID
- **WHEN** both buttons are created with the shared control
- **THEN** they have the same style, icon and behavior

#### Scenario: A page adds its own button style
- **GIVEN** a dashboard page
- **WHEN** a button is added without the shared control
- **THEN** the application tests fail and name that file

#### Scenario: Read-only mode
- **GIVEN** a read-only dashboard with a delete button and a copy button
- **WHEN** the page opens
- **THEN** delete is disabled with the shared explanation and copy is enabled

## Out Of Scope

- Links, tabs, toggles, selectable rows and cards, favorite stars, the navigation menu toggle, drop zones, pin references, search results, the zoom, level and view controls of diagrams, and the drawing tools and handles of the image editor.

## Code Bindings

- `B401` → `ActionRole` in `src/groundcontrol/config/conventions.py` (`resolved`)
- `B402` → `ActionKind` in `src/groundcontrol/config/conventions.py` (`resolved`)
- `B403` → `Action` in `src/groundcontrol/config/conventions.py` (`resolved`)
- `B405` → `action_button` in `src/groundcontrol/dashboard/actions.py` (`resolved`)
- `B406` → `src/groundcontrol/dashboard/assets/css/actions.css` in `src/groundcontrol/dashboard/assets/css/actions.css` (`resolved`)
- `B410` → `src/groundcontrol/dashboard/assets/js/action_button.js` in `src/groundcontrol/dashboard/assets/js/action_button.js` (`resolved`)

## Outgoing Relations

- `refines` → [S051 — Consistent frontend interactions and visual semantics](../entities/s051-consistent-frontend-interactions-and-visual-semantics.md)

## Backlinks (Referenced By)

- [S051 — Consistent frontend interactions and visual semantics](../entities/s051-consistent-frontend-interactions-and-visual-semantics.md) (`parent_of`)
- [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md) (`formalizes`)
- [THM080 — Buttons with the same function look and behave the same](../concepts/thm080-buttons-with-the-same-function-look-and-behave-the-same.md) (`formalizes`)
- [THM081 — An icon identifies one action](../concepts/thm081-an-icon-identifies-one-action.md) (`formalizes`)
- [THM082 — Legacy buttons never increase](../concepts/thm082-legacy-buttons-never-increase.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
