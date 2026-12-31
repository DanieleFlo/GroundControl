"""Project Flows dashboard pages (`/flows`, `/flows/{flow_id}`) and same-origin transport."""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Annotated

from fastapi import Header, HTTPException
from fastapi.responses import FileResponse
from nicegui import app, ui

from groundcontrol.dashboard.layout import app_shell, loading_page
from groundcontrol.dashboard.state import get_context

_TOKEN = secrets.token_urlsafe(32)
_Token = Annotated[str, Header(alias="X-GC-Flow")]
# Actions that change no project data.
_READS = ("feed", "show", "below", "source", "toggle_favorite")
_ELK_PATH = Path(__file__).resolve().parent.parent / "assets" / "js" / "vendor" / "elk.bundled.js"


class _Flows(
    ui.element,
    component="../assets/js/flows.js",
    dependencies=[
        "../assets/js/action_button.js",
        "../assets/js/near_end.js",
        "../assets/js/spec_descent.js",
    ],
):
    """Mounted interactive Project Flows component using vendored ELK compound layout."""


def _authorize(token: str, action: str):
    ctx = get_context()
    if token != _TOKEN or (ctx.read_only and action not in _READS):
        raise HTTPException(403, "Dashboard is read-only or expired")
    return ctx.engine()


def _request(payload: dict, token: _Token):
    action = str(payload.get("action", ""))
    eng = _authorize(token, action)
    try:
        if action == "feed":
            return eng.flow_feed(
                sort_mode="strip",
                loaded_ids=[str(key) for key in payload.get("loaded_ids", [])],
                append=bool(payload.get("append")),
            )
        if action == "show":
            ver = payload.get("version")
            other = payload.get("compare_to")
            return eng.get_flow(
                str(payload["id"]),
                version=int(ver) if ver is not None else None,
                compare_to=int(other) if other is not None else None,
            )
        if action == "below":
            return eng.descent.step(str(payload["id"]))
        if action == "source":
            return eng.descent.source(str(payload["id"]))
        if action == "toggle_favorite":
            favs = eng.toggle_favorite_flow(str(payload["id"]))
            return {"favorite_flow_ids": favs}
        if action == "delete":
            return eng.delete_flow(str(payload["id"]), actor="human", rationale="Deleted in dashboard UI")
        raise ValueError(f"Unsupported flow action: {action}")
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc


def _elk_bundle():
    return FileResponse(
        _ELK_PATH,
        media_type="application/javascript",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=86400"},
    )


def register_flows_pages() -> None:
    """Register `/flows`, `/flows/{flow_id}`, `/gc-flow`, and the vendored ELK bundle."""
    app.post("/gc-flow")(_request)
    app.get("/gc-flow/assets/elk.bundled.js")(_elk_bundle)

    @ui.page("/flows")
    @ui.page("/flows/{flow_id}")
    @loading_page
    def flows_page(flow_id: str = "") -> None:
        ctx = get_context()
        prefs = ctx.engine().get_ui_preferences()
        prompts = json.dumps(
            {
                "sync": prefs.flow_prompt_sync,
                "create": prefs.flow_prompt_create,
                "modify": prefs.flow_prompt_modify,
            }
        )
        ui.add_head_html('<script src="/gc-flow/assets/elk.bundled.js"></script>')
        with app_shell("/flows", "Project Flows") as live:
            ui.label("Project Flows").classes("text-2xl font-bold gc-heading")
            element = _Flows().classes("w-full")
            element.props.update(
                {
                    "token": _TOKEN,
                    "flowid": flow_id,
                    "readonly": ctx.read_only,
                    "prompts": prompts,
                }
            )

            def refresh() -> None:
                # Returning the response would make NiceGUI await it too late and log an error.
                ui.run_javascript("window.dispatchEvent(new Event('gc-flows-refresh'))")

            live.on_change(refresh)
