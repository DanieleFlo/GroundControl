---
id: S058
kind: spec
category: entities
scope: groundcontrol.dx
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 462c410ed49d
---

# S058 — Mix soft color tokens in a hue-safe color space

Use color-mix(in oklab) or (in srgb) for the soft and border tokens, and make the audit interpolate in the declared color space.

- **Kind:** `spec` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dx` | **Effective Policy:** `approval_required` (from `DOM001`)

## Purpose

Use color-mix(in oklab) or (in srgb) for the soft and border tokens, and make the audit interpolate in the declared color space.


## Requirements

### Requirement: R01 (`ubiquitous`)

The system SHALL use color-mix(in oklab) or (in srgb) for the soft and border tokens, and make the audit interpolate in the declared color space..

## Scenarios

#### Scenario: Approved proposal: Mix soft color tokens in a hue-safe color space
- **GIVEN** In the Light theme the derived soft tokens use color-mix(in oklch) with a white surface of hue 0, so browsers shift the hue: --gc-success-soft renders pink, as in the IN SYNC badge. The contrast audit does not notice because it interpolates in OKLab.
- **WHEN** the behavior described by 'Mix soft color tokens in a hue-safe color space' is executed
- **THEN** Use color-mix(in oklab) or (in srgb) for the soft and border tokens, and make the audit interpolate in the declared color space.

## Code Bindings

- `B362` → `groundcontrol.dashboard.accessibility.parse_css_color` in `src/groundcontrol/dashboard/accessibility.py` (`resolved`)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM067 — Mixing a color with a gray in OKLab keeps its hue](../concepts/thm067-mixing-a-color-with-a-gray-in-oklab-keeps-its-hue.md) (`formalizes`)
- [S010 — Modern Baseline CSS Design System for Frontend](../entities/s010-modern-baseline-css-design-system-for-frontend.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
