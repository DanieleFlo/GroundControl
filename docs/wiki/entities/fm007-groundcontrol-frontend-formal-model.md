---
id: FM007
kind: formal_model
category: entities
scope: groundcontrol.dashboard
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
---

# FM007 — GroundControl.Frontend Formal Model

Formalizes NiceGUI read-only safety, Baseline CSS token compliance, EU EN 301 549 / WCAG 2.1 AA contrast thresholds, and snapshot-invariant UI preferences.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dashboard` | **Effective Policy:** `approval_required` (from `DOM001`)

**Chapters**

- L23-26 ~23 tok Details — Module: GroundControl.Frontend

## Details

- **Module:** GroundControl.Frontend
- **Path:** formal/GroundControl/Frontend.lean

## Outgoing Relations

- `depends_on` → [FM001 — GroundControl.Core Foundational Formal Model](../entities/fm001-groundcontrol-core-foundational-formal-model.md) (GroundControl.Frontend imports FM001)
- `parent_of` → [THM007 — Read-Only Dashboard Mutation Guard Theorem](../concepts/thm007-read-only-dashboard-mutation-guard-theorem.md)
- `parent_of` → [THM010 — Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem](../concepts/thm010-baseline-css-cascade-layers-dark-token-redeclaration-theorem.md)
- `parent_of` → [THM012 — EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem](../concepts/thm012-eu-en-301-549-wcag-2-1-aa-dual-theme-contrast-theorem.md)
- `parent_of` → [THM021 — Persistent UI Preferences Snapshot Invariance Theorem](../concepts/thm021-persistent-ui-preferences-snapshot-invariance-theorem.md)
- `parent_of` → [THM033 — Only pending loads past the delay show a skeleton](../concepts/thm033-only-pending-loads-past-the-delay-show-a-skeleton.md)
- `parent_of` → [THM045 — Deletion preserves stale and completed Todos](../concepts/thm045-deletion-preserves-stale-and-completed-todos.md)
- `parent_of` → [THM046 — Agent evidence is independent of stroke samples](../concepts/thm046-agent-evidence-is-independent-of-stroke-samples.md)
- `parent_of` → [THM047 — Marquee selection is independent of drag direction](../concepts/thm047-marquee-selection-is-independent-of-drag-direction.md)
- `parent_of` → [THM051 — Named route shell survives both load outcomes](../concepts/thm051-named-route-shell-survives-both-load-outcomes.md)
- `parent_of` → [THM052 — Narrow viewport initially exposes an accessible menu](../concepts/thm052-narrow-viewport-initially-exposes-an-accessible-menu.md)
- `parent_of` → [THM054 — Semantic workflow tones distinguish every task state](../concepts/thm054-semantic-workflow-tones-distinguish-every-task-state.md)
- `parent_of` → [THM055 — Responsive drawer avoids asynchronous initial state request](../concepts/thm055-responsive-drawer-avoids-asynchronous-initial-state-request.md)
- `parent_of` → [THM056 — Continuous workflow history retains the loaded prefix](../concepts/thm056-continuous-workflow-history-retains-the-loaded-prefix.md)
- `parent_of` → [THM057 — Overview Todo feed grouping, Show New filter, and 45-item prefix retention](../concepts/thm057-overview-todo-feed-grouping-show-new-filter-and-45-item-prefix-r.md)
- `parent_of` → [THM067 — Mixing a color with a gray in OKLab keeps its hue](../concepts/thm067-mixing-a-color-with-a-gray-in-oklab-keeps-its-hue.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM007 — Read-Only Dashboard Mutation Guard Theorem](../concepts/thm007-read-only-dashboard-mutation-guard-theorem.md) (`depends_on`)
- [THM010 — Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem](../concepts/thm010-baseline-css-cascade-layers-dark-token-redeclaration-theorem.md) (`depends_on`)
- [THM012 — EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem](../concepts/thm012-eu-en-301-549-wcag-2-1-aa-dual-theme-contrast-theorem.md) (`depends_on`)
- [THM021 — Persistent UI Preferences Snapshot Invariance Theorem](../concepts/thm021-persistent-ui-preferences-snapshot-invariance-theorem.md) (`depends_on`)
- [THM033 — Only pending loads past the delay show a skeleton](../concepts/thm033-only-pending-loads-past-the-delay-show-a-skeleton.md) (`depends_on`)
- [THM045 — Deletion preserves stale and completed Todos](../concepts/thm045-deletion-preserves-stale-and-completed-todos.md) (`depends_on`)
- [THM046 — Agent evidence is independent of stroke samples](../concepts/thm046-agent-evidence-is-independent-of-stroke-samples.md) (`depends_on`)
- [THM047 — Marquee selection is independent of drag direction](../concepts/thm047-marquee-selection-is-independent-of-drag-direction.md) (`depends_on`)
- [THM051 — Named route shell survives both load outcomes](../concepts/thm051-named-route-shell-survives-both-load-outcomes.md) (`depends_on`)
- [THM052 — Narrow viewport initially exposes an accessible menu](../concepts/thm052-narrow-viewport-initially-exposes-an-accessible-menu.md) (`depends_on`)
- [THM054 — Semantic workflow tones distinguish every task state](../concepts/thm054-semantic-workflow-tones-distinguish-every-task-state.md) (`depends_on`)
- [THM055 — Responsive drawer avoids asynchronous initial state request](../concepts/thm055-responsive-drawer-avoids-asynchronous-initial-state-request.md) (`depends_on`)
- [THM056 — Continuous workflow history retains the loaded prefix](../concepts/thm056-continuous-workflow-history-retains-the-loaded-prefix.md) (`depends_on`)
- [THM057 — Overview Todo feed grouping, Show New filter, and 45-item prefix retention](../concepts/thm057-overview-todo-feed-grouping-show-new-filter-and-45-item-prefix-r.md) (`depends_on`)
- [FM011 — GroundControl.Uniformity Formal Model](../entities/fm011-groundcontrol-uniformity-formal-model.md) (`depends_on`)
- [FM012 — GroundControl.Settings Formal Model](../entities/fm012-groundcontrol-settings-formal-model.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
