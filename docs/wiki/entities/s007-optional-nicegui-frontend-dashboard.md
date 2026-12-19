---
id: S007
kind: spec
category: entities
scope: groundcontrol.dashboard
revision: 15
status: active
effective_policy: mutable
policy_source: S007
snapshot: 2ced834c1458
---

# S007 — Optional NiceGUI Frontend Dashboard

Provide a local-first NiceGUI human supervision dashboard with bounded navigation, compact Overview, Settings and Complexity explorers, live source inspection, exclusions management and non-destructive real-time live sync.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `15`
- **Scope:** `groundcontrol.dashboard` | **Effective Policy:** `mutable` (from `S007`)

## Purpose

Provide a local-first NiceGUI human supervision dashboard with bounded navigation, compact Overview, Settings and Complexity explorers, live source inspection, exclusions management and non-destructive real-time live sync.


## Constraints

- Maintain EN 301 549 / WCAG 2.1 AA contrast in Light and Dark themes using semantic `gc-*` tokens only.
- Keep CSS, JS, and HTML in dedicated asset files under `src/groundcontrol/dashboard/assets/`.
- Never access `engine.repo.*` from dashboard pages (Law of Demeter).

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

The dashboard SHALL be installable as optional extra `groundcontrol[ui]`, bind to `127.0.0.1` by default, escape untrusted text against XSS, and strictly disable mutating controls in `--read-only` mode.

### Requirement: REQ-02 (`ubiquitous`)

Dashboard pages MUST keep long lists inside bounded viewport containers using search, collapsible grouping, pagination, a single-workflow selector, or scroll-triggered batched loading. The Overview workflow task feed uses continuous scrolling through retained loaded batches as specified in REQ-26.

### Requirement: REQ-03 (`ubiquitous`)

Lean & Formal Explorer (`/lean`) SHALL group artifacts under collapsible Lean module accordions and render live-extracted formatted Lean 4 source code, docstrings, line numbers, clickable Imports/Used-By links, formalized specs, and conformance test links.

### Requirement: REQ-04 (`ubiquitous`)

Exclusions & Ignores (`/exclusions`) SHALL provide 4 live KPIs, an Add Rule form with live impact preview and mandatory reason, a filterable paginated Configured Rules tab, a Live Excluded Preview tab, and an Inline Directives Guide & scanner.

### Requirement: REQ-05 (`event_driven`)

When `.spec/`, `formal/**/*.lean`, `docs/**/*.md`, search indexes, or required Python files change on disk, all dashboard routes SHALL update live without manual browser reloads while preserving active form inputs, search filters, pagination pages, selections, and in-progress approval notes.

### Requirement: REQ-06 (`ubiquitous`)

Overview (`/`), Specifications (`/specs`), Knowledge Graph (`/graph`), and Workflows (`/workflows`) SHALL visualize the Trunk-Branch-Leaf tree, Dual Lean overlay, inline Start Workflow Task form, and separate 3-dimension coverage KPIs.

### Requirement: R8 (`event_driven`)

WHEN a route loads, the dashboard SHALL show a delayed accessible skeleton before slow work, honor reduced motion and clear on success or error without masking live updates.

### Requirement: REQ-19 (`event_driven`)

WHEN a large graph opens, the explorer SHALL show a bounded neighborhood, name the active scope, support focus by ID or title, full graph, filters, reset and explicit impact analysis without rereading policies for every node.

### Requirement: REQ-20 (`event_driven`)

WHEN selecting or opening a specification, the hierarchy SHALL reveal and mark its path, preserve expanded branches across filtering and live refresh, and avoid rebuilding the tree on selection.

### Requirement: REQ-21 (`ubiquitous`)

The Knowledge Graph SHALL format every node label with a readable title and ID at every density, expose full titles in a browsable list, and allow following incoming and outgoing links and returning to the previous view.

### Requirement: REQ-22 (`event_driven`)

WHEN a user follows graph connections, the explorer SHALL retain the visited route on the map with highlighted links and clickable named steps, mark the current node, support jumping back to a step and fit narrow viewports.

### Requirement: REQ-23 (`ubiquitous`)

The map panel SHALL group Back, Full graph and Reset view in the upper right inside its border, above the path and canvas, including on narrow screens.

### Requirement: REQ-24 (`ubiquitous`)

The shared header SHALL show the brand and navigation controls, with Settings containing the persisted theme and viewing preferences, and centralized English language resources and configuration defaults organized by responsibility. Search and notifications SHALL remain accessible.

### Requirement: REQ-25 (`ubiquitous`)

Overview SHALL show six compact responsive KPI cards, including approvals and maximum measured file complexity with the configured threshold. The Complexity explorer SHALL display project-relative source paths as an expandable tree with exact verification scores, unavailable reasons and copy-path controls.

### Requirement: REQ-26 (`event_driven`)

WHEN viewing Overview, the full-width workflow task feed SHALL initially load up to 45 tasks of all states. When the user scrolls near the end, the feed SHALL automatically append up to 45 previously unseen tasks beneath the loaded records without removing earlier records, resetting the scroll position, or exposing manual Load more or Previous tasks buttons. The feed SHALL preserve the visible history on live refresh, avoid duplicates, expose accessible loading/end/error feedback and allow retry after a read failure. The Verification History panel SHALL show its chart above latest run diagnostics.

## Scenarios

#### Scenario: Paginate large code bindings list
- **GIVEN** A project has more than 15 registered Python code bindings
- **WHEN** A supervisor opens `/bindings`
- **THEN** The left pane renders at most 15 items per page with Previous/Next pagination controls and search/status filters

#### Scenario: Non-destructive live refresh preserves user work
- **GIVEN** A supervisor is typing feedback in `/approvals` or drafting an exclusion rule in `/exclusions`
- **WHEN** An agent creates a new approval or updates a backend file
- **THEN** The page updates its live list/KPIs automatically while preserving the supervisor's unsaved text input

#### Scenario: Enforce read-only mode across mutating pages
- **GIVEN** The dashboard is started with `--read-only`
- **WHEN** A user visits `/approvals`, `/workflows`, `/exclusions`, or `/docs`
- **THEN** All mutating buttons are disabled and state mutations are rejected

#### Scenario: TSK-008
- **GIVEN** a slow dashboard route
- **WHEN** the user navigates
- **THEN** a busy placeholder appears and clears when the route settles

#### Scenario: Explore a dense graph
- **GIVEN** a dense project
- **WHEN** the user focuses a node and resets
- **THEN** the local view is restored and hidden nodes remain discoverable

#### Scenario: Retain the selected path
- **GIVEN** two expanded branches
- **WHEN** the user selects a nested leaf and clears a filter
- **THEN** the selected leaf remains visible and the other branch stays open

#### Scenario: Browse a dense graph by name
- **GIVEN** More than sixteen nodes including long titles
- **WHEN** The user opens Full graph, selects a named node, follows a relationship and goes back
- **THEN** Labels contain titles and IDs, the selected neighborhood changes on navigation and Back restores the previous view.

#### Scenario: Retrace the graph path
- **GIVEN** Three connected nodes A to B to C and no direct edge A to C
- **WHEN** The user follows A to B to C and returns to A
- **THEN** At C the map includes A and B alongside direct neighbors. Returning to A trims the path. On a narrow viewport the map fits the available width.

#### Scenario: Locate graph controls
- **GIVEN** The graph panel in desktop or narrow view
- **WHEN** The user explores nodes
- **THEN** The panel retains a right-aligned navigation toolbar above the path and graph.

#### Scenario: Browse settings and complexity
- **GIVEN** A project with configured preferences and measured sources
- **WHEN** The user opens Settings and Complexity
- **THEN** The theme is persisted and the explorer displays exact scores and relative paths

#### Scenario: Load workflow history
- **GIVEN** A project has more than 90 tasks including completed tasks and the first 45 are loaded
- **WHEN** The user scrolls near the bottom of the workflow task pane multiple times
- **THEN** Each next batch of up to 45 is appended below the loaded records; earlier records remain reachable by scrolling up, every task appears at most once, and no paging buttons are needed

## Assumptions

- Dashboard operates locally against the workspace `.spec/` directory.

## Out Of Scope

- Multi-tenant cloud hosting or remote internet exposure without reverse-proxy auth.

## Code Bindings

- `B005` → `groundcontrol.dashboard.app.register_all_pages` in `src/groundcontrol/dashboard/app.py` (`resolved`)
- `B093` → `groundcontrol.dashboard.app.run_dashboard` in `src/groundcontrol/dashboard/app.py` (`resolved`)
- `B100` → `groundcontrol.dashboard.layout.status_badge` in `src/groundcontrol/dashboard/layout.py` (`resolved`)
- `B101` → `groundcontrol.dashboard.layout.app_shell` in `src/groundcontrol/dashboard/layout.py` (`resolved`)
- `B105` → `groundcontrol.dashboard.pages.graph.register_graph_page` in `src/groundcontrol/dashboard/pages/graph.py` (`resolved`)
- `B108` → `groundcontrol.dashboard.pages.overview.register_overview_page` in `src/groundcontrol/dashboard/pages/overview.py` (`resolved`)
- `B110` → `groundcontrol.dashboard.pages.specifications.register_specifications_pages` in `src/groundcontrol/dashboard/pages/specifications.py` (`resolved`)
- `B113` → `groundcontrol.dashboard.state.DashboardContext` in `src/groundcontrol/dashboard/state.py` (`resolved`)
- `B114` → `groundcontrol.dashboard.state.configure_context` in `src/groundcontrol/dashboard/state.py` (`resolved`)
- `B115` → `groundcontrol.dashboard.state.get_context` in `src/groundcontrol/dashboard/state.py` (`resolved`)
- `B195` → `groundcontrol.dashboard.layout.render_pagination_bar` in `src/groundcontrol/dashboard/layout.py` (`resolved`)
- `B229` → `groundcontrol.dashboard.layout.loading_page` in `src/groundcontrol/dashboard/layout.py` (`resolved`)
- `B275` → `groundcontrol.dashboard.pages.settings.register_settings_page` in `src/groundcontrol/dashboard/pages/settings.py` (`resolved`)
- `B276` → `groundcontrol.dashboard.pages.complexity.register_complexity_page` in `src/groundcontrol/dashboard/pages/complexity.py` (`resolved`)
- `B277` → `groundcontrol.dashboard.pages.overview_history.render_verification_history` in `src/groundcontrol/dashboard/pages/overview_history.py` (`resolved`)
- `B278` → `groundcontrol.dashboard.pages.overview_tasks.render_task_feed` in `src/groundcontrol/dashboard/pages/overview_tasks.py` (`resolved`)
- `B279` → `groundcontrol.services.complexity.complexity_report` in `src/groundcontrol/services/complexity.py` (`resolved`)
- `B294` → `groundcontrol.services.workflows.WorkflowService._retained_task_page` in `src/groundcontrol/services/workflows.py` (`resolved`)

## Outgoing Relations

- `parent_of` → [S032 — Route-specific dashboard loading skeletons](../entities/s032-route-specific-dashboard-loading-skeletons.md)
- `parent_of` → [S051 — Consistent frontend interactions and visual semantics](../entities/s051-consistent-frontend-interactions-and-visual-semantics.md)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [S005 — Frontend Notification and Before/After Diff Approval Gate](../entities/s005-frontend-notification-and-before-after-diff-approval-gate.md) (`depends_on`)
- [S009 — Documentation RAG and Hybrid Search via Google Gemini Embedding 2](../entities/s009-documentation-rag-and-hybrid-search-via-google-gemini-embedding-.md) (`depends_on`)
- [S010 — Modern Baseline CSS Design System for Frontend](../entities/s010-modern-baseline-css-design-system-for-frontend.md) (`refines`)
- [S011 — Karpathy LLM Wiki Hierarchical Documentation Architecture](../entities/s011-karpathy-llm-wiki-hierarchical-documentation-architecture.md) (`depends_on`)
- [S012 — EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing](../entities/s012-eu-accessibility-compliance-en-301-549-wcag-2-1-aa-and-automated.md) (`constrains`)
- [S015 — Service Layer Architecture, Encapsulation, and Zero-Leak Boundaries](../entities/s015-service-layer-architecture-encapsulation-and-zero-leak-boundarie.md) (`constrains`)
- [S021 — Persistent Frontend User Preferences Across Sessions](../entities/s021-persistent-frontend-user-preferences-across-sessions.md) (`constrains`)
- [S023 — Hierarchical Trunk-Branch-Leaf Grounding for Specifications and Dual Lean 4 Artifacts](../concepts/s023-hierarchical-trunk-branch-leaf-grounding-for-specifications-and-.md) (`constrains`)
- [THM007 — Read-Only Dashboard Mutation Guard Theorem](../concepts/thm007-read-only-dashboard-mutation-guard-theorem.md) (`formalizes`)
- [S026 — File, Symbol, and Inline Code Exclusion Rules & Dedicated Management Page](../entities/s026-file-symbol-and-inline-code-exclusion-rules-dedicated-management.md) (`depends_on`)
- [THM033 — Only pending loads past the delay show a skeleton](../concepts/thm033-only-pending-loads-past-the-delay-show-a-skeleton.md) (`formalizes`)
- [THM056 — Continuous workflow history retains the loaded prefix](../concepts/thm056-continuous-workflow-history-retains-the-loaded-prefix.md) (`formalizes`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
