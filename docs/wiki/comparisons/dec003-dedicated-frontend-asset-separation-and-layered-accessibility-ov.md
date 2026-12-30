---
id: DEC003
kind: decision
category: comparisons
scope: groundcontrol.dashboard.assets
revision: 3
status: active
effective_policy: mutable
policy_source: DEC003
---

# DEC003 — Dedicated Frontend Asset Separation and Layered Accessibility Overrides

Keep CSS, JS, and HTML templates in dedicated asset files and apply the accessibility overrides in the CSS cascade layer `overrides`.

- **Kind:** `decision` | **Status:** `active` | **Revision:** `3`
- **Scope:** `groundcontrol.dashboard.assets` | **Effective Policy:** `mutable` (from `DEC003`)

- **Context:** Inline CSS/JS/HTML strings inside Python dashboard modules reduced maintainability and allowed Quasar/Tailwind defaults to override dark-mode contrast.
- **Decision:** Store CSS (tokens.css, base.css, layout.css, components.css), JS (shortcuts.js), and HTML templates (unified_diff.html, report.html) in dedicated asset directories, with .gc-* and body.body--dark overrides in the cascade layer `overrides`, which guarantee WCAG 2.1 AA contrast. Among !important rules an earlier layer wins, so an unlayered rule would lose to the Quasar layer `quasar_importants`.

## Consequences

- Assets are loaded cleanly via assets/loader.py with mtime-aware caching.
- All Markdown links in /docs are rewritten via WikiService.rewrite_links_for_ui() and sanitized server-side plus client-side.

## Alternatives

- Keep CSS/HTML inline inside NiceGUI Python page modules
- Rely exclusively on Tailwind utility classes without custom OKLCH tokens
## Outgoing Relations

- `applies_to` → [S012 — EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Automated Contrast Auditing](../entities/s012-eu-accessibility-compliance-en-301-549-wcag-2-1-aa-and-automated.md) (Unlayered overrides enforce dark/light contrast over Quasar defaults)

## Backlinks (Referenced By)

- [DOM003 — Frontend Dashboard (NiceGUI)](../entities/dom003-frontend-dashboard-nicegui.md) (`parent_of`)

---
Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)
