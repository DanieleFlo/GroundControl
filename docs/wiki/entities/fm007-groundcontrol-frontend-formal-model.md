---
id: FM007
kind: formal_model
category: entities
scope: groundcontrol.dashboard
revision: 1
status: active
effective_policy: approval_required
policy_source: DOM001
snapshot: 3e0f08e79c1a
---

# FM007 — GroundControl.Frontend Formal Model

Formalizes NiceGUI read-only safety, Baseline CSS token compliance, EU EN 301 549 / WCAG 2.1 AA contrast thresholds, and snapshot-invariant UI preferences.

- **Kind:** `formal_model` | **Status:** `active` | **Revision:** `1`
- **Scope:** `groundcontrol.dashboard` | **Effective Policy:** `approval_required` (from `DOM001`)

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
- `parent_of` → [THM039 — Graph path and viewport bounds](../concepts/thm039-graph-path-and-viewport-bounds.md)

## Backlinks (Referenced By)

- [DOM001 — Core Knowledge & Verification Engine](../entities/dom001-core-knowledge-verification-engine.md) (`parent_of`)
- [THM007 — Read-Only Dashboard Mutation Guard Theorem](../concepts/thm007-read-only-dashboard-mutation-guard-theorem.md) (`depends_on`)
- [THM010 — Baseline CSS Cascade Layers & Dark Token Redeclaration Theorem](../concepts/thm010-baseline-css-cascade-layers-dark-token-redeclaration-theorem.md) (`depends_on`)
- [THM012 — EU EN 301 549 / WCAG 2.1 AA Dual-Theme Contrast Theorem](../concepts/thm012-eu-en-301-549-wcag-2-1-aa-dual-theme-contrast-theorem.md) (`depends_on`)
- [THM021 — Persistent UI Preferences Snapshot Invariance Theorem](../concepts/thm021-persistent-ui-preferences-snapshot-invariance-theorem.md) (`depends_on`)
- [THM033 — Only pending loads past the delay show a skeleton](../concepts/thm033-only-pending-loads-past-the-delay-show-a-skeleton.md) (`depends_on`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
