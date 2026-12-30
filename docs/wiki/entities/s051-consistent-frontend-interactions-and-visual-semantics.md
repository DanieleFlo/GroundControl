---
id: S051
kind: spec
category: entities
scope: groundcontrol.dashboard.consistency
revision: 6
status: active
effective_policy: mutable
policy_source: S051
---

# S051 — Consistent frontend interactions and visual semantics

Make recurring dashboard interactions recognizable and predictable through shared accessible presentation conventions.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `6`
- **Scope:** `groundcontrol.dashboard.consistency` | **Effective Policy:** `mutable` (from `S051`)


**Chapters**

- L35-37 ~71 tok Requirement: REQ-01 (`ubiquitous`) — Equivalent recurring actions SHALL use shared controls, consistent English labels, icon…
- L39-41 ~70 tok Requirement: REQ-02 (`ubiquitous`) — Preview-to-full-page navigation SHALL use a single compact forward-arrow link aligned…
- L43-45 ~56 tok Requirement: REQ-03 (`ubiquitous`) — Overview SHALL expose the same preview link on all six KPI cards, Todos (/todos), and…
- L47-49 ~68 tok Requirement: REQ-04 (`ubiquitous`) — Workflow task states SHALL use the same semantic palette in Overview, Workflows and task…
- L51-53 ~51 tok Requirement: REQ-05 (`ubiquitous`) — Shared styles SHALL follow S010 and S012, provide visible focus, adequate contrast and…
- L55-57 ~54 tok Requirement: REQ-06 (`ubiquitous`) — Equivalent loading, empty, retry and error feedback SHALL follow shared presentation…
- L59-61 ~83 tok Requirement: REQ-07 (`ubiquitous`) — Todo workflow navigation (Human Notes -> Agent Plan), live capture indicators (LIVE badge…
- L63-65 ~45 tok Requirement: REQ-08 (`ubiquitous`) — Every dashboard button SHALL take its style, icon and read-only behavior from the action…
- L67-82 ~239 tok Scenarios — GIVEN six Overview KPIs and summary panels
- L84-86 ~67 tok Assumptions — Equivalent preview links include Overview KPIs, Todos and verification panels, Exclusions…

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Equivalent recurring actions SHALL use shared controls, consistent English labels, icon meanings, placement, typography, spacing, hover, focus and disabled behavior across routes; contextual entity links and back actions SHALL remain recognizable.

### Requirement: REQ-02 (`ubiquitous`)

Preview-to-full-page navigation SHALL use a single compact forward-arrow link aligned with its plain heading, opening the corresponding internal route in the current tab with a destination-specific accessible name, tooltip and keyboard focus.

### Requirement: REQ-03 (`ubiquitous`)

Overview SHALL expose the same preview link on all six KPI cards, Todos (`/todos`), and Verification History (`/verification`); equivalent dashboard previews SHALL reuse the same control.

### Requirement: REQ-04 (`ubiquitous`)

Workflow task states SHALL use the same semantic palette in Overview, Workflows and task detail: proposed teal, active blue, blocked on approval amber, completed green and cancelled gray, alongside readable state labels in both themes.

### Requirement: REQ-05 (`ubiquitous`)

Shared styles SHALL follow S010 and S012, provide visible focus, adequate contrast and usable keyboard and touch targets, and adapt to the responsive shell under S049.

### Requirement: REQ-06 (`ubiquitous`)

Equivalent loading, empty, retry and error feedback SHALL follow shared presentation conventions and remain understandable while live refresh preserves user context under S007.

### Requirement: REQ-07 (`ubiquitous`)

Todo workflow navigation (`Human Notes` -> `Agent Plan`), live capture indicators (`LIVE` badge with red frame), and screenshot annotation tools (`Highlight` vs `Pen`) SHALL use unmistakable semantic iconography and EN 301 549 / WCAG 2.1 AA compliant tokens across both Light and Dark themes.

### Requirement: REQ-08 (`ubiquitous`)

Every dashboard button SHALL take its style, icon and read-only behavior from the action catalog of S064. A page MUST NOT choose them itself.

## Scenarios

#### Scenario: Open a preview
- **GIVEN** six Overview KPIs and summary panels
- **WHEN** a user looks at headings and activates a preview link using keyboard or touch
- **THEN** headings are plain and the same recognizable icon opens the correct page with a destination-specific accessible name

#### Scenario: Recognize workflow state
- **GIVEN** five persisted workflow task states and either theme
- **WHEN** the same task appears in Overview and Workflows or task detail
- **THEN** its color and visible label are consistent and distinguish it from the other states

#### Scenario: Responsive feedback
- **GIVEN** a narrow viewport and a live task list
- **WHEN** A user scrolls near the end of the task feed or encounters a temporary read failure
- **THEN** The bounded scroll viewport retains the loaded history, automatically appends the next available 45 tasks, and provides accessible feedback and retry without routine manual paging

## Assumptions

- Equivalent preview links include Overview KPIs, Todos and verification panels, Exclusions coverage preview and Settings exclusions section; entity-specific references, global navigation, explicit commands and back links retain their contextual labels.

## Code Bindings

- `B291` → `groundcontrol.dashboard.layout.preview_heading` in `src/groundcontrol/dashboard/layout.py` (`resolved`)
- `B292` → `groundcontrol.dashboard.layout.workflow_state_badge` in `src/groundcontrol/dashboard/layout.py` (`resolved`)

## Outgoing Relations

- `refines` → [S010 — Modern Baseline CSS Design System for Frontend](../entities/s010-modern-baseline-css-design-system-for-frontend.md)
- `parent_of` → [S064 — One catalog, style and behavior for dashboard actions](../entities/s064-one-catalog-style-and-behavior-for-dashboard-actions.md)

## Backlinks (Referenced By)

- [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (`parent_of`)
- [THM054 — Semantic workflow tones distinguish every task state](../concepts/thm054-semantic-workflow-tones-distinguish-every-task-state.md) (`formalizes`)
- [S064 — One catalog, style and behavior for dashboard actions](../entities/s064-one-catalog-style-and-behavior-for-dashboard-actions.md) (`refines`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
