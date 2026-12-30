---
id: S012
kind: contract
category: entities
scope: groundcontrol.dashboard.accessibility
revision: 3
status: active
effective_policy: approval_required
policy_source: S012
---

# S012 — EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing

Guarantee both Light and Dark dashboard themes satisfy EU Accessibility Act / EN 301 549 / WCAG 2.1 Level AA color contrast and enforce it via automated mathematical auditing.

- **Kind:** `contract` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol.dashboard.accessibility` | **Effective Policy:** `approval_required` (from `S012`)


**Chapters**

- L32-34 ~27 tok Inputs — Dashboard CSS token definitions (tokens.css, components.css) and dashboard Python source…
- L36-38 ~34 tok Outputs — Contrast audit report covering every foreground/background pair in both Light and Dark…
- L40-42 ~23 tok Preconditions — OKLCH and color-mix() token definitions are parseable from assets/css/.
- L44-47 ~53 tok Postconditions — All normal text, links, and badges achieve >= 4.50:1 contrast ratio in both Light and…
- L49-52 ~34 tok Errors — Contrast ratio below 4.50:1 (SC 1.4.3) or 3.00:1 (SC 1.4.11)
- L54-66 ~137 tok Requirements — Normal text, links, and status badges MUST achieve at least 4.50:1 WCAG 2.1 contrast…
- L68-73 ~85 tok Scenarios — GIVEN Dashboard tokens and components CSS are loaded
- L75-77 ~23 tok Assumptions — WCAG 2.1 relative luminance is computed accurately from OKLCH to linear sRGB.
- L79-81 ~16 tok Out Of Scope — Automated screen-reader audio synthesis testing.

## Inputs

- Dashboard CSS token definitions (`tokens.css`, `components.css`) and dashboard Python source files

## Outputs

- Contrast audit report covering every foreground/background pair in both Light and Dark themes plus static Tailwind color scan

## Preconditions

- OKLCH and `color-mix()` token definitions are parseable from `assets/css/`.

## Postconditions

- All normal text, links, and badges achieve >= 4.50:1 contrast ratio in both Light and Dark themes.
- All UI borders, icons, and focus indicators achieve >= 3.00:1 contrast ratio in both themes.

## Errors

- Contrast ratio below 4.50:1 (SC 1.4.3) or 3.00:1 (SC 1.4.11)
- Hardcoded non-adaptive Tailwind color class in dashboard Python

## Requirements

### Requirement: REQ-01 (`ubiquitous`)

Normal text, links, and status badges MUST achieve at least 4.50:1 WCAG 2.1 contrast ratio in both Light and Dark themes.

### Requirement: REQ-02 (`ubiquitous`)

UI borders, icons, and focus rings MUST achieve at least 3.00:1 WCAG 2.1 contrast ratio in both Light and Dark themes.

### Requirement: REQ-03 (`ubiquitous`)

Automated tests in `tests/test_accessibility.py` SHALL audit token contrast, derived dark-mode `color-mix()` tokens, and dashboard Python source classes on every test run.

## Scenarios

#### Scenario: Pass EU EN 301 549 contrast audit in Light and Dark themes
- **GIVEN** Dashboard tokens and components CSS are loaded
- **WHEN** `audit_dashboard_contrast()` and `audit_dashboard_source_classes()` execute
- **THEN** Zero contrast failures and zero static Tailwind color violations are reported across both themes

## Assumptions

- WCAG 2.1 relative luminance is computed accurately from OKLCH to linear sRGB.

## Out Of Scope

- Automated screen-reader audio synthesis testing.

## Code Bindings

- `B010` → `groundcontrol.dashboard.accessibility.audit_dashboard_contrast` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B082` → `groundcontrol.dashboard.accessibility.RGBA` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B083` → `groundcontrol.dashboard.accessibility.ContrastCheck` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B084` → `groundcontrol.dashboard.accessibility.oklch_to_rgba` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B085` → `groundcontrol.dashboard.accessibility.rgba_to_oklab` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B086` → `groundcontrol.dashboard.accessibility.oklab_to_rgba` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B087` → `groundcontrol.dashboard.accessibility.composite_over` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B088` → `groundcontrol.dashboard.accessibility.relative_luminance` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B089` → `groundcontrol.dashboard.accessibility.contrast_ratio` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B090` → `groundcontrol.dashboard.accessibility.parse_css_color` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B091` → `groundcontrol.dashboard.accessibility.parse_css_theme_tokens` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B092` → `groundcontrol.dashboard.accessibility.audit_dashboard_source_classes` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)
- `B342` → `src/groundcontrol/dashboard/assets/css/base.css` in `src/groundcontrol/dashboard/assets/css/base.css` (`resolved`)
- `B343` → `src/groundcontrol/dashboard/assets/css/components.css` in `src/groundcontrol/dashboard/assets/css/components.css` (`resolved`)
- `B344` → `src/groundcontrol/dashboard/assets/css/layout.css` in `src/groundcontrol/dashboard/assets/css/layout.css` (`resolved`)
- `B345` → `src/groundcontrol/dashboard/assets/css/tokens.css` in `src/groundcontrol/dashboard/assets/css/tokens.css` (`resolved`)

## Outgoing Relations

- `depends_on` → [S010 — Modern Baseline CSS Design System for Frontend](../entities/s010-modern-baseline-css-design-system-for-frontend.md) (Accessibility tokens and overrides build on Baseline CSS design system)
- `constrains` → [S007 — Optional NiceGUI Frontend Dashboard](../entities/s007-optional-nicegui-frontend-dashboard.md) (Contrast guarantees constrain all 11 NiceGUI dashboard pages)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)
- [DEC003 — Dedicated Frontend Asset Separation and Layered Accessibility Overrides](../comparisons/dec003-dedicated-frontend-asset-separation-and-layered-accessibility-ov.md) (`applies_to`)
- [S021 — Persistent Frontend User Preferences Across Sessions](../entities/s021-persistent-frontend-user-preferences-across-sessions.md) (`depends_on`)
- [THM012 — EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem](../concepts/thm012-eu-en-301-549-wcag-2-1-aa-dual-theme-contrast-theorem.md) (`formalizes`)
- [T001 — Python-to-Lean 4 Differential Conformance Test Suite](../entities/t001-python-to-lean-4-differential-conformance-test-suite.md) (`verifies`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
