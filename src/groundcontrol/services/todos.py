"""Mutations shared by dashboard, CLI and agent workflows."""

import json
import re
from datetime import UTC, datetime

from groundcontrol.ir.spec_schema import SPEC_STRICT_KINDS
from groundcontrol.ir.todos import TodoBlock, TodoPlan, TodoRecord
from groundcontrol.retrieval.todos import find_todos
from groundcontrol.services.todo_media import resolve_asset, store_upload
from groundcontrol.storage.todos import TodoStore


def _now():
    return datetime.now(UTC).isoformat()


def _read_block(data, existing):
    """Keep local layers when round-tripping a compact block with the same media."""
    if isinstance(data, dict) and "pins" in data:
        data = data.copy()
        data.pop("pins")
        previous = existing.get(data.get("id"))
        if previous and previous.path == data.get("path"):
            data.update(source=previous.source, annotations=previous.annotations)
    return TodoBlock.model_validate(data)


def _edit(todo, data):
    if "title" in data:
        todo.title = data["title"]
    if "blocks" in data:
        existing = {b.id: b for b in todo.blocks}
        blocks = [_read_block(b, existing) for b in data["blocks"]]
        for block in blocks:
            for path in (block.path, block.source):
                if path and path not in todo.assets:
                    raise ValueError("Unregistered attachment")
        if todo.plan and blocks != todo.blocks:
            todo.review_changes = True
        todo.blocks = blocks


def _publish(todo, plan, root):
    parsed = TodoPlan.model_validate(plan)
    for ref in parsed.evidence:
        resolve_asset(root, todo, ref.path)
        if ref.step and ref.step > len(parsed.steps):
            raise ValueError("Unknown evidence step")
    todo.plan = parsed
    todo.versions.append(parsed)
    todo.version = len(todo.versions)
    todo.draft = None
    todo.state = "planned"
    todo.review_changes = False


def _transition(todo, action, data, root):
    if action == "edit":
        _edit(todo, data)
    elif action == "draft":
        todo.draft = data.get("plan", {})
    elif action == "publish":
        _publish(todo, data.get("plan"), root)
    elif action == "withdraw" and todo.state == "planned":
        todo.state = "new"
        todo.plan = None
        todo.review_changes = False
    elif action == "complete" and todo.state == "planned":
        for ref in todo.plan.evidence:
            resolve_asset(root, todo, ref.path)
        todo.state = "completed"
        todo.completed_at = _now()
    elif action == "reopen" and todo.state == "completed":
        todo.state = "planned"
        todo.completed_at = None
    else:
        raise ValueError(f"Cannot {action} a {todo.state} Todo")


class TodoService:
    def __init__(self, repo, rag):
        self.repo = repo
        self.store = TodoStore(repo.project_root)
        self.rag = rag

    def create(self, title, *, actor="cli"):
        with self.store.session(write=True) as db:
            now = _now()
            todo = TodoRecord(
                id=self.store.next_id(db),
                title=title,
                created_at=now,
                updated_at=now,
                activity=[dict(actor=actor, action="create", at=now)],
            )
            self.store.save(db, todo)
            return todo.model_dump(mode="json")

    def search(self, *args, **kwargs):
        return find_todos(self.store, self.rag, *args, **kwargs)

    @staticmethod
    def agent_view(data):
        """Project full records onto current, rendered evidence for CLI consumers."""
        if "blocks" not in data:
            return data
        view = {k: v for k, v in data.items() if k not in {"activity", "uploads", "versions"}}
        blocks = []
        for block in data["blocks"]:
            item = {k: block[k] for k in ("id", "path", "text", "alt", "seconds")}
            item["pins"] = [
                {"number": a["number"], "text": a["text"]}
                for a in block["annotations"]
                if a["tool"] == "Pin"
            ]
            blocks.append(item)
        paths = {b["path"] for b in blocks}
        for plan in (data["plan"], data["draft"]):
            paths.update(ref["path"] for ref in (plan or {}).get("evidence", []))
        view["blocks"] = blocks
        view["assets"] = {p: mime for p, mime in data["assets"].items() if p in paths}
        return view

    def show(self, key, *, plan_only=False):
        with self.store.session() as db:
            todo = self.store.read(db, key)
        if not plan_only:
            return todo.model_dump(mode="json")
        result = todo.model_dump(
            include={"id", "title", "revision", "version", "state", "plan", "review_changes"}
        )
        result["assets"] = (
            {r.path: todo.assets[r.path] for r in todo.plan.evidence} if todo.plan else {}
        )
        return result

    def asset(self, key, path):
        with self.store.session() as db:
            todo = self.store.read(db, key)
        return resolve_asset(self.store.root, todo, path)

    def backlinks(self, key):
        if not self.store.path.exists():
            return []
        with self.store.session() as db:
            return [
                r[0]
                for r in db.execute(
                    """SELECT id FROM records WHERE
               ? IN (SELECT value FROM json_each(body,'$.tasks')) OR
               ? IN (SELECT value FROM json_each(body,'$.specs')) ORDER BY id""",
                    (key, key),
                )
            ]

    def link_options(self):
        """Return just the identifiers and labels accepted by the work picker."""
        return [
            {"id": task.id, "name": task.goal, "kind": "tasks"} for task in self.repo.list_tasks()
        ] + [
            {"id": node.id, "name": node.title, "kind": "specs"}
            for node in self.repo.list_nodes()
            if node.kind in SPEC_STRICT_KINDS
        ]

    def _links(self, todo, action, data):
        for kind in ("tasks", "specs"):
            current = getattr(todo, kind)
            for key in data.get(kind, []):
                if action == "unlink":
                    if key in current:
                        current.remove(key)
                    continue
                if kind == "tasks":
                    valid = re.fullmatch(r"TSK-\d+", key) and self.repo.get_task(key)
                else:
                    node = re.fullmatch(r"[a-zA-Z0-9_.-]+", key) and self.repo.get_node(key)
                    valid = node and node.kind in SPEC_STRICT_KINDS
                if not valid:
                    raise ValueError(f"Unknown {kind} link: {key}")
                if key not in current:
                    current.append(key)

    def change(self, key, action, revision, *, actor="cli", dry_run=False, **data):
        with self.store.session(write=True) as db:
            todo = self.store.read(db, key)
            if revision != todo.revision:
                raise ValueError(
                    f"Conflict: current revision is {todo.revision}. Reload and reconcile changes."
                )
            if todo.state == "completed" and action not in ("reopen", "link", "unlink"):
                raise ValueError("Reopen the completed Todo first")
            if action == "delete":
                if not dry_run:
                    self.store.archive(db, key)
                return {"id": key}
            if action in ("complete", "link", "unlink"):
                self._links(todo, action, data)
            if action not in ("link", "unlink"):
                _transition(todo, action, data, self.store.root)
            return self._commit(db, todo, action, actor, dry_run)

    def _commit(self, db, todo, action, actor, dry_run=False):
        todo.revision += 1
        todo.updated_at = _now()
        todo.activity.append(dict(actor=actor, action=action, at=todo.updated_at))
        checked = TodoRecord.model_validate(todo.model_dump(warnings=False))
        if not dry_run:
            self.store.save(db, checked)
        return checked.model_dump(mode="json")

    def upload(
        self, key, revision, operation, name, stream, *, replace="", actor="dashboard", layers="[]"
    ):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", operation):
            raise ValueError("Invalid upload ID")
        with self.store.session() as db:
            todo = self.store.read(db, key)
            if operation in todo.uploads:
                return todo.model_dump()
            if todo.state == "completed" or todo.revision != revision:
                raise ValueError(f"Upload unavailable at revision {todo.revision}")
        path, mime = store_upload(self.store.root, key, name, stream)
        try:
            with self.store.session(write=True) as db:
                todo = self.store.read(db, key)
                if todo.revision != revision:
                    raise ValueError(f"Conflict: current revision is {todo.revision}")
                todo.assets[path] = mime
                todo.uploads[operation] = path
                if replace:
                    block = next((b for b in todo.blocks if b.id == replace), None)
                    if (
                        not block
                        or not todo.assets.get(block.path, "").startswith("image/")
                        or not mime.startswith("image/")
                    ):
                        raise ValueError("Select an image block")
                    updated = block.model_dump()
                    updated.update(
                        source=block.source or block.path, path=path, annotations=json.loads(layers)
                    )
                    todo.blocks[todo.blocks.index(block)] = TodoBlock.model_validate(updated)
                else:
                    todo.blocks.append(TodoBlock(id=operation, path=path, text=name))
                todo.review_changes = bool(todo.plan)
                return self._commit(db, todo, "upload", actor)
        except Exception:
            (self.store.root / path).unlink()
            raise
