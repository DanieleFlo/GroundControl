---
id: S010
kind: spec
category: entities
scope: groundcontrol.dashboard.styles
revision: 2
status: active
effective_policy: mutable
policy_source: S010
snapshot: 9e45998136c5
---

# S010 — Modern Baseline CSS Design System for Frontend

Apply Google Modern Web Guidance Baseline CSS architecture across the NiceGUI dashboard using cascade layers, OKLCH semantic tokens, container queries, and reduced-motion respect.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `2`
- **Scope:** `groundcontrol.dashboard.styles` | **Effective Policy:** `mutable` (from `S010`)

## Purpose

Apply Google Modern Web Guidance Baseline CSS architecture across the NiceGUI dashboard using cascade layers, OKLCH semantic tokens, container queries, and reduced-motion respect.


## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Dashboard stylesheets MUST organize rules using CSS Cascade Layers (`@layer`) and OKLCH / `color-mix()` semantic custom properties in dedicated asset files.

### Requirement: REQ-02 (`ubiquitous`)

Dashboard stylesheets SHALL declare `color-scheme: light dark`, re-declare derived `color-mix()` tokens in `body.body--dark`, and support `@container` queries, `:focus-visible`, tabular numerals, and `prefers-reduced-motion`.

### Requirement: REQ-03 (`ubiquitous`)

Dashboard Python files MUST NOT contain hardcoded non-adaptive Tailwind color classes.

## Scenarios

#### Scenario: Verify Baseline CSS tokens and zero Tailwind color leaks
- **GIVEN** Dashboard CSS assets and Python page modules exist
- **WHEN** The accessibility and CSS token audit runs
- **THEN** Cascade layers, dark-mode derived tokens, and zero static Tailwind color violations are confirmed

## Assumptions

- Target browsers support Baseline Modern CSS features (Chrome, Edge, Firefox, Safari).

## Out Of Scope

- Legacy IE11 fallback stylesheets.

## Code Bindings

- `B008` → `groundcontrol.dashboard.styles.get_dashboard_css` in `src/groundcontrol/dashboard/styles.py` (`resolved`)
- `B094` → `groundcontrol.dashboard.assets.loader.load_stylesheet` in `src/groundcontrol/dashboard/assets/loader.py` (`resolved`)
- `B095` → `groundcontrol.dashboard.assets.loader.load_dashboard_styles` in `src/groundcontrol/dashboard/assets/loader.py` (`resolved`)
- `B096` → `groundcontrol.dashboard.assets.loader.load_script` in `src/groundcontrol/dashboard/assets/loader.py` (`resolved`)
- `B097` → `groundcontrol.dashboard.assets.loader.render_html_template` in `src/groundcontrol/dashboard/assets/loader.py` (`resolved`)
- `B098` → `groundcontrol.dashboard.assets.loader.load_dashboard_head_html` in `src/groundcontrol/dashboard/assets/loader.py` (`resolved`)
- `B116` → `groundcontrol.dashboard.styles.get_dashboard_head` in `src/groundcontrol/dashboard/styles.py` (`resolved`)

## Outgoing Relations

- `refines` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Defines CSS architecture for the NiceGUI dashboard)
- `parent_of` → [S058 — Mix soft color tokens in a hue-safe color space](../entities/s058-mix-soft-color-tokens-in-a-hue-safe-color-space.md)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [S012 — EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing](../entities/s012-eu-accessibility-compliance-en-301-549-wcag-2-1-aa-and-automated.md) (`depends_on`)
- [THM010 — Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem](../concepts/thm010-baseline-css-cascade-layers-dark-token-redeclaration-theorem.md) (`formalizes`)
- [S051 — Consistent frontend interactions and visual semantics](../entities/s051-consistent-frontend-interactions-and-visual-semantics.md) (`refines`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
