"""Comparative Before/After Diff Viewer for Human-in-the-Loop Approvals."""

from __future__ import annotations

import difflib
import html
import json
from typing import Any

from nicegui import ui

from groundcontrol.dashboard.assets.loader import render_html_template
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import ApprovalDiffEntry, ApprovalRequest


def _pretty_value(val: Any) -> str:
    if isinstance(val, (dict, list)):
        return json.dumps(val, indent=2, sort_keys=True, ensure_ascii=False)
    if val is None:
        return "null"
    return str(val)


def _render_list_diff(before_list: list[Any], after_list: list[Any]) -> None:
    before_strs = [str(x) for x in before_list]
    after_strs = [str(x) for x in after_list]
    matcher = difflib.SequenceMatcher(a=before_strs, b=after_strs)
    with ui.column().classes("w-full gap-1"):
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for item in before_strs[i1:i2]:
                    ui.label(f"  {item}").classes(
                        "text-xs font-mono gc-muted px-2 py-0.5 gc-card-subtle w-full"
                    )
            elif tag == "delete":
                for item in before_strs[i1:i2]:
                    ui.label(f"- {item}").classes("text-xs font-mono gc-diff-line-del w-full")
            elif tag == "insert":
                for item in after_strs[j1:j2]:
                    ui.label(f"+ {item}").classes("text-xs font-mono gc-diff-line-add w-full")
            elif tag == "replace":
                for item in before_strs[i1:i2]:
                    ui.label(f"- {item}").classes("text-xs font-mono gc-diff-line-del w-full")
                for item in after_strs[j1:j2]:
                    ui.label(f"+ {item}").classes("text-xs font-mono gc-diff-line-add w-full")


def _flatten_fields(data: dict[str, Any]) -> dict[str, Any]:
    """Lift nested `payload` keys to readable top-level paths for clean field comparison."""
    out: dict[str, Any] = {}
    for k, v in data.items():
        if k == "payload" and isinstance(v, dict):
            for pk, pv in v.items():
                out[f"payload.{pk}"] = pv
        else:
            out[k] = v
    return out


def _render_side_by_side_entry(entry: ApprovalDiffEntry, *, show_unchanged: bool) -> None:
    before_flat = _flatten_fields(entry.before)
    after_flat = _flatten_fields(entry.after)
    review = after_flat.pop("requirement_review", [])
    all_keys = sorted(set(before_flat) | set(after_flat))

    with ui.card().classes("gc-card w-full shadow-none p-3"):
        with ui.row().classes("items-center justify-between w-full mb-2"):
            with ui.row().classes("items-center gap-2"):
                ui.badge(entry.entity_kind, color="indigo").props("outline")
                ui.label(f"{entry.entity_id} — {entry.entity_title}").classes(
                    "font-semibold gc-heading"
                )
        if review:
            ui.label(f"Changed or removed clauses ({len(review)})").classes("font-bold gc-text-warning")
            ui.label("Verify boundary tests before approval. A matching ID alone does not guarantee equivalent behavior.").classes("text-xs gc-muted")
            with ui.column().classes("w-full gc-scroll-pane-sm"):
                for item in review:
                    targets = ", ".join(item["destination_ids"]) or "No matching requirement"
                    ui.label(f"{item['source']} -> {targets}").classes("font-bold text-xs gc-heading")
                    ui.label(_pretty_value(item["clause"])).classes("text-xs whitespace-pre-wrap break-words")
        changed_count = 0
        for key in all_keys:
            b_val = before_flat.get(key)
            a_val = after_flat.get(key)
            is_changed = b_val != a_val
            if not is_changed and not show_unchanged:
                continue
            if is_changed:
                changed_count += 1
            with ui.column().classes("w-full gc-row-divider pt-2 mt-1"):
                with ui.row().classes("items-center gap-2"):
                    ui.label(key).classes("text-xs font-semibold uppercase tracking-wide gc-muted")
                    if is_changed:
                        ui.badge("CHANGED", color="amber").classes("text-[10px]")
                    else:
                        ui.badge("UNCHANGED", color="grey").classes("text-[10px]")
                if isinstance(b_val, list) and isinstance(a_val, list) and is_changed:
                    _render_list_diff(b_val, a_val)
                else:
                    with ui.element("div").classes("gc-diff-grid"):
                        with ui.column().classes(
                            "gc-diff-before" if is_changed else "gc-diff-unchanged"
                        ):
                            ui.label("BEFORE").classes("text-[10px] font-bold gc-muted")
                            ui.label(_pretty_value(b_val)).classes(
                                "text-xs font-mono whitespace-pre-wrap break-words"
                            )
                        with ui.column().classes(
                            "gc-diff-after" if is_changed else "gc-diff-unchanged"
                        ):
                            ui.label("AFTER (PROPOSED)").classes("text-[10px] font-bold gc-muted")
                            ui.label(_pretty_value(a_val)).classes(
                                "text-xs font-mono whitespace-pre-wrap break-words"
                            )
        if changed_count == 0 and not show_unchanged:
            ui.label("No field differences detected.").classes("text-xs gc-muted italic")


def _render_unified_entry(entry: ApprovalDiffEntry) -> None:
    before_lines = json.dumps(entry.before, indent=2, sort_keys=True, ensure_ascii=False).splitlines()
    after_lines = json.dumps(entry.after, indent=2, sort_keys=True, ensure_ascii=False).splitlines()
    diff_lines = list(
        difflib.unified_diff(
            before_lines,
            after_lines,
            fromfile=f"{entry.entity_id} (before)",
            tofile=f"{entry.entity_id} (proposed)",
            lineterm="",
        )
    )
    rendered_html_lines: list[str] = []
    for line in diff_lines:
        esc = html.escape(line)
        if line.startswith("+") and not line.startswith("+++"):
            cls = "gc-udiff-add"
        elif line.startswith("-") and not line.startswith("---"):
            cls = "gc-udiff-del"
        elif line.startswith("@@"):
            cls = "gc-udiff-hunk"
        else:
            cls = "gc-udiff-ctx"
        rendered_html_lines.append(f'<div class="{cls}">{esc}</div>')
    rows = "".join(rendered_html_lines) or '<div class="gc-udiff-ctx">No textual diff.</div>'
    html_block = render_html_template("unified_diff.html", rows=rows)
    with ui.card().classes("gc-card w-full p-3"):
        ui.label(f"{entry.entity_id} — {entry.entity_title}").classes("font-semibold text-sm mb-2")
        ui.html(html_block, sanitize=False).classes("w-full")


def render_approval_diff(req: ApprovalRequest) -> None:
    """Render interactive Before/After diff viewer with Side-by-Side, Unified, and Raw JSON modes."""
    prefs = get_context().engine().get_ui_preferences()
    state = {"mode": prefs.diff_mode, "show_unchanged": prefs.diff_show_unchanged}

    with ui.row().classes("items-center justify-between w-full mb-2"):
        ui.label("Deterministic Before / After Comparison").classes(
            "text-sm font-semibold gc-heading"
        )
        with ui.row().classes("items-center gap-3"):
            unchanged_switch = ui.switch("Show unchanged fields", value=state["show_unchanged"])
            mode_toggle = ui.toggle(
                {"side_by_side": "Side-by-Side", "unified": "Unified", "raw": "Raw JSON"},
                value=state["mode"],
            ).props("dense no-caps unelevated toggle-color=indigo")

    container = ui.column().classes("w-full gap-3")

    def redraw() -> None:
        container.clear()
        with container:
            if not req.diff.entries:
                ui.label("No entity field diff attached to this request.").classes(
                    "text-xs gc-muted italic"
                )
                return
            if state["mode"] == "side_by_side":
                for entry in req.diff.entries:
                    _render_side_by_side_entry(entry, show_unchanged=state["show_unchanged"])
            elif state["mode"] == "unified":
                for entry in req.diff.entries:
                    _render_unified_entry(entry)
            else:
                raw_json = json.dumps(
                    [e.model_dump(mode="json") for e in req.diff.entries],
                    indent=2,
                    sort_keys=True,
                    ensure_ascii=False,
                )
                ui.code(raw_json, language="json").classes("w-full text-xs")

    def on_mode_change(e: Any) -> None:
        state["mode"] = e.value
        get_context().engine().update_ui_preferences(diff_mode=e.value)
        redraw()

    def on_switch_change(e: Any) -> None:
        state["show_unchanged"] = bool(e.value)
        get_context().engine().update_ui_preferences(diff_show_unchanged=bool(e.value))
        redraw()

    mode_toggle.on_value_change(on_mode_change)
    unchanged_switch.on_value_change(on_switch_change)
    redraw()
