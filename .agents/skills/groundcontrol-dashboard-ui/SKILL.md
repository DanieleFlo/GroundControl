---
name: groundcontrol-dashboard-ui
description: Repo-local skill for developing GroundControl's own NiceGUI dashboard — Baseline CSS (`@layer`, OKLCH tokens, dark-mode `color-mix()` re-declaration), EU EN 301 549 / WCAG 2.1 AA contrast auditing, bounded layouts, real-time live sync, and NiceGUI testing patterns. Activate when editing `src/groundcontrol/dashboard/` or `tests/test_accessibility.py`.
scope: repo-local
---

# GroundControl Dashboard UI & Accessibility Guide (Repo-Local)

This skill applies **only** to developing GroundControl's own NiceGUI frontend (`src/groundcontrol/dashboard/`). It is intentionally NOT bundled into external projects initialized via `groundcontrol init`.

## 1. Strict Asset & Service Separation (`I005`, `I011`)

- Keep all CSS, JS, and HTML templates in dedicated files under `src/groundcontrol/dashboard/assets/` (`tokens.css`, `layout.css`, `components.css`, etc.) and `src/groundcontrol/services/templates/`.
- Dashboard pages are **thin presentation adapters**: call only public `GroundControlEngine` methods—never access `engine.repo.*` or mutate `.spec/` directly.
- Respect read-only mode (`S007`) and persist user preferences (`S021`, e.g. dark/light theme) via engine preference methods.

## 2. Google Modern Web Baseline CSS & EU Accessibility (`I006`, `I010`, `S012`)

- Use `@layer` cascade layers, OKLCH semantic tokens, `color-scheme: light dark`, `@container` queries, `:focus-visible`, and `prefers-reduced-motion`.
- **CRITICAL dark-mode rule:** Every derived `color-mix()` CSS custom property declared in `:root` MUST be re-declared inside `body.body--dark` so CSS variable inheritance computes against dark-mode tokens!
- **NEVER use hardcoded static Tailwind color classes** (like `text-gray-600`, `bg-slate-100`, `text-emerald-700`) in dashboard Python files—always use semantic CSS classes backed by tokens.
- Verify both Light and Dark themes pass EU EN 301 549 / WCAG 2.1 Level AA contrast ratios via `uv run --no-sync pytest tests/test_accessibility.py`.

## 3. Buttons: One Function, One Look (`S064`)

- In Python create every button with `action_button(ActionKind.<kind>, on_click, ...)` from `dashboard/actions.py`. In JavaScript use `<action-button kind="<kind>">` from `action_button.js`, which reads the same catalog. `IconButton` is only for editor and media tools that are not catalog actions. Never call `ui.button` in a page and never add a page-specific button style.
- The kind says what the button does, and decides style, icon and read-only behavior. `label` only names the object, as in "Delete Flow".
- If no kind fits, add it to `config/conventions.py` and `formal/GroundControl/Uniformity.lean` together.
- `tests/test_uniformity.py` fails for every other button, except the structural controls listed there by name.

## 4. Bounded Viewport Layouts & Pagination (`S007`)

Keep long lists inside bounded viewport containers. The Overview Todos feed follows S007 REQ-26 and automatically appends batches of up to 45 records while retaining earlier records in the same scrollbar. It exposes a retry action only after a read failure. Each section of `/todos` does the same (S044 R30) through `todo_section.js`; in JavaScript use `nearEnd` from `near_end.js` to decide when to load. Use the existing pagination patterns for other long lists.
- Use `.gc-master-pane`, `.gc-scroll-pane`, `.gc-scroll-pane-sm`, `.gc-lean-code`, and `.gc-pagination-bar`.
- Reuse the shared `render_pagination_bar(...)` helper from `src/groundcontrol/dashboard/layout.py`.

## 5. Non-Destructive Real-Time Live Sync

All dashboard routes use `app_shell(...)` which yields a `_LiveSyncHandle` polling lightweight `compute_state_token()` every `1.5s`:

```python
with app_shell(engine, title="...", active_path="...") as live:
    ...
    live.on_change(refresh_panel)
```

- Refresh ONLY dynamic display containers—never reset active form inputs, search boxes, pagination cursors, selected items, or in-progress `/approvals` reviewer notes.
- In `/approvals`, a decision MUST keep the decided request in view with its result. Only the reader moves on, with "Next request". The address, the selected row and the shown request always agree (S005).
- Describe changes with `services/approval_review.py`, never with serialized data. Decision buttons stay in the sticky bar.

## 6. NiceGUI Testing Patterns

- Run NiceGUI `user_simulation()` inside `asyncio.run(...)` (do NOT use `@pytest.mark.asyncio`).
- Call `dash_app.register_all_pages(force=True)` inside `user_simulation()`.
- Wrap programmatic `.set_value(...)` calls in `with user.client:`.
- Because `user.find(...).elements` returns an unordered `set`, locate inputs by `placeholder` or specific props rather than positional indexing.
