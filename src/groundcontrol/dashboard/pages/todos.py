"""Todo dashboard pages and same-origin local editor transport."""

import json
import secrets
from typing import Annotated

from fastapi import Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from nicegui import app, ui

from groundcontrol.config.ui.preferences import TASK_BATCH_SIZE
from groundcontrol.dashboard.layout import app_shell, loading_page
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.todo_preview import previews

_TOKEN = secrets.token_urlsafe(32)
_Token = Annotated[str, Header(alias="X-GC-Todo")]


class _Todos(
    ui.element,
    component="../assets/js/todos.js",
    dependencies=[
        "../assets/js/action_button.js",
        "../assets/js/icon_button.js",
        "../assets/js/near_end.js",
        "../assets/js/todo_canvas.js",
        "../assets/js/todo_dots.js",
        "../assets/js/todo_editor.js",
        "../assets/js/todo_markdown.js",
        "../assets/js/todo_section.js",
    ],
):
    """Keep live editing and screen sharing local to one mounted component."""


def _authorize(token, action):
    ctx = get_context()
    if token != _TOKEN or (ctx.read_only and action not in ("list", "show", "workflows")):
        raise HTTPException(403, "Dashboard is read-only or expired")
    return ctx.engine()


def _request(payload: dict, token: _Token):
    action = payload.get("action")
    eng = _authorize(token, action)
    todos = eng.todos
    key = payload.get("id", "")
    try:
        if action == "list":
            return todos.inbox(
                payload.get("query", ""),
                payload.get("states"),
                payload.get("mode", "hybrid"),
                limits=payload.get("limits"),
                priorities=payload.get("priorities"),
            )
        if action == "priority":
            return todos.set_priority(key, payload["priority"])
        if action == "show":
            return todos.show(key)
        if action == "link_options":
            return todos.link_options()
        if action == "workflows":
            return [w.id for w in eng.list_workflows()]
        if action == "create":
            return todos.create(payload["title"], actor="dashboard")
        if action in ("profiles", "start", "stop"):
            return previews(eng.project_root, action, payload.get("name", ""))
        data = {
            k: payload[k]
            for k in (
                "blocks",
                "title",
                "tasks",
                "specs",
                "plan",
                "task_id",
                "status",
                "notes",
                "approval_id",
                "subtask_id",
                "done",
            )
            if k in payload
        }
        return todos.change(key, action, payload["revision"], actor="dashboard", **data)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        raise HTTPException(422, str(exc)) from exc


def _upload(
    key: str,
    revision: int,
    operation: str,
    file: UploadFile,
    token: _Token,
    replace: str = "",
    layers: Annotated[str, Form()] = "[]",
):
    service = _authorize(token, "upload").todos
    try:
        return service.upload(
            key, revision, operation, file.filename, file.file, replace=replace, layers=layers
        )
    except (ValueError, OSError) as exc:
        raise HTTPException(422, str(exc)) from exc


def _media(key: str, name: str):
    try:
        path, mime = get_context().engine().todos.asset(key, f".spec/todos/{key}/media/{name}")
    except ValueError as exc:
        raise HTTPException(404, "Unknown attachment") from exc
    return FileResponse(
        path,
        media_type=mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Cache-Control": "private, no-store",
        },
    )


def register_todo_pages():
    app.post("/gc-todo")(_request)
    app.post("/gc-todo/upload")(_upload)
    app.get("/gc-todo/media/{key}/{name}")(_media)

    @ui.page("/todos")
    @ui.page("/todos/{todo_id}")
    @loading_page
    def workspace(todo_id: str = ""):
        ctx = get_context()
        prefs = ctx.engine().get_ui_preferences()
        prompts = json.dumps(
            {
                "create": prefs.todo_prompt_create,
                "modify": prefs.todo_prompt_modify,
                "implement": prefs.todo_prompt_implement,
            }
        )
        with app_shell("/todos", "Todos"):
            element = _Todos().classes("w-full")
            element.props.update(
                {
                    "token": _TOKEN,
                    "todoid": todo_id,
                    "readonly": ctx.read_only,
                    "prompts": prompts,
                    "batch": TASK_BATCH_SIZE,
                }
            )
