"""Mutations shared by dashboard, CLI and agent workflows."""

import json
import re
import sys
from datetime import UTC, datetime

from groundcontrol.ir.models import ApprovalStatus, NodeKind
from groundcontrol.ir.spec_schema import SPEC_STRICT_KINDS
from groundcontrol.ir.todos import Priorities, TaskStatuses, TodoBlock, TodoPlan, TodoRecord
from groundcontrol.retrieval.todos import find_todos, todo_texts, todo_vectors_path
from groundcontrol.services.approvals import CONFLICT
from groundcontrol.services.todo_inbox import inbox_sections
from groundcontrol.services.todo_media import resolve_asset, store_upload
from groundcontrol.storage.todos import TodoStore


def _now():
    return datetime.now(UTC).isoformat()


def _as_dict(item):
    return item.model_dump(mode="json") if hasattr(item, "model_dump") else item


def task_progress(task) -> dict:
    """Compute deterministic completion percentage for one plan task."""
    data = _as_dict(task)
    subtasks = data.get("subtasks") or []
    total = len(subtasks)
    done = sum(1 for sub in subtasks if sub.get("done"))
    status = data.get("status", "pending")
    if total:
        fraction = done / total
    else:
        fraction = 1.0 if status == "done" else 0.0
    return {
        "id": data["id"],
        "title": data["title"],
        "status": status,
        "done_subtasks": done,
        "total_subtasks": total,
        "progress_pct": round(100 * fraction),
        "_fraction": fraction,
    }


def _is_snapshot_verified(repo) -> bool:
    lock = repo.load_lockfile()
    return bool(
        lock.verified_run
        and lock.verified_snapshot == repo.compute_snapshot()
        and lock.verification_digest == repo.verification_digest()
    )


def plan_progress(plan) -> dict:
    """Compute aggregate status counts and global completion percentage for a macro-task."""
    data = _as_dict(plan)
    raw_tasks = data.get("tasks") or []
    per_task = [task_progress(t) for t in raw_tasks]
    counts = {state: 0 for state in TaskStatuses}
    for t in per_task:
        counts[t["status"]] += 1
    active = [t for t in per_task if t["status"] != "cancelled"]
    total_tasks = len(active)
    done_subtasks = sum(t["done_subtasks"] for t in active)
    total_subtasks = sum(t["total_subtasks"] for t in active)
    total_fraction = sum(t["_fraction"] for t in active)
    for t in per_task:
        t.pop("_fraction")
    pct = round(100 * total_fraction / total_tasks) if total_tasks else 0
    if counts["in_progress"] > 0:
        execution_state = "in_progress"
    elif counts["blocked"] > 0:
        execution_state = "blocked"
    elif counts["failed"] > 0:
        execution_state = "failed"
    elif total_tasks and counts["done"] == total_tasks:
        execution_state = "done"
    else:
        execution_state = "pending"
    return {
        "execution_state": execution_state,
        "has_failures": counts["failed"] > 0,
        "has_blocked": counts["blocked"] > 0,
        "progress_pct": pct,
        "total_tasks": total_tasks,
        "status_counts": counts,
        "done_subtasks": done_subtasks,
        "total_subtasks": total_subtasks,
        "tasks": per_task,
    }


def _waits_for_run(todo: TodoRecord) -> bool:
    """Tell whether every task is done, so that only a verified snapshot is missing."""
    if todo.plan is None or todo.state != "planned":
        return False
    active = [t for t in todo.plan.tasks if t.status != "cancelled"]
    return bool(active) and all(t.status == "done" for t in active)


def _completion_blocked_reason(todo: TodoRecord, *, verified: bool) -> str | None:
    if _waits_for_run(todo) and not verified:
        return "Run 'spec run' to verify the current snapshot before completing this Todo."
    return None


def _progress_summary(progress: dict) -> dict:
    return {k: v for k, v in progress.items() if k != "tasks"}


def _dump(todo: TodoRecord, *, verified: bool = True) -> dict:
    data = todo.model_dump(mode="json")
    data["progress"] = plan_progress(todo.plan) if todo.plan else None
    data["completion_blocked"] = _completion_blocked_reason(todo, verified=verified)
    return data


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


def derive_todo_state(plan, *, verified: bool = True) -> str:
    """Derive canonical Todo lifecycle state from its published plan tasks and verification."""
    if plan is None:
        return "new"
    data = _as_dict(plan)
    tasks = data.get("tasks") or []
    if any(t.get("status") == "failed" for t in tasks):
        return "failed"
    active = [t for t in tasks if t.get("status") != "cancelled"]
    if active and all(t.get("status") == "done" for t in active) and verified:
        return "completed"
    return "planned"


def _sync_todo_state(todo: TodoRecord, *, verified: bool = True) -> None:
    derived = derive_todo_state(todo.plan, verified=verified)
    todo.state = derived
    if derived == "completed":
        todo.completed_at = todo.completed_at or _now()
    else:
        todo.completed_at = None


def _valid_spec_ids(repo) -> set[str]:
    return {
        node.id
        for node in repo.list_nodes()
        if node.kind in SPEC_STRICT_KINDS or node.kind == NodeKind.decision
    }


def _publish(todo, plan, root, repo):
    parsed = TodoPlan.model_validate(plan)
    valid_workflows = {w.id for w in repo.list_workflows()}
    if valid_workflows:
        for task in parsed.tasks:
            if task.workflow_id not in valid_workflows:
                choices = ", ".join(sorted(valid_workflows))
                raise ValueError(
                    f"Task '{task.id}' requires a valid workflow_id (got '{task.workflow_id}'; available: {choices})"
                )
    valid_specs = _valid_spec_ids(repo)
    for task in parsed.tasks:
        for sid in task.spec_ids:
            if sid not in valid_specs:
                raise ValueError(f"Task '{task.id}' references unknown specification ID: {sid}")
    task_ids = {t.id for t in parsed.tasks}
    for ref in parsed.evidence:
        resolve_asset(root, todo, ref.path)
        if ref.step and ref.step > len(parsed.tasks):
            raise ValueError("Unknown evidence step")
        if ref.task_id and ref.task_id not in task_ids:
            raise ValueError("Unknown evidence task")
    todo.plan = parsed
    todo.versions.append(parsed)
    todo.version = len(todo.versions)
    todo.draft = None
    _sync_todo_state(todo, verified=_is_snapshot_verified(repo))
    todo.review_changes = False


def _update_task_status(todo, data, *, verified: bool = True):
    raw_ids = data.get("task_ids")
    task_ids = list(raw_ids) if raw_ids is not None else [data.get("task_id")]
    status = data.get("status")
    if status not in TaskStatuses:
        raise ValueError(f"Invalid task status: {status}")
    by_id = {t.id: t for t in todo.plan.tasks}
    targets = []
    for task_id in task_ids:
        if task_id not in by_id:
            raise ValueError(f"Unknown task ID: {task_id}")
        targets.append(by_id[task_id])
    notes = data.get("notes")
    append_note = data.get("append_note")
    check_subtasks = bool(data.get("check_subtasks"))
    approval_id = data.get("approval_id")
    if approval_id is not None:
        approval_id = approval_id.strip() or None
        if approval_id is not None and not re.fullmatch(r"APR-\d+", approval_id):
            raise ValueError(f"Invalid approval ID: {approval_id}")
    for task in targets:
        if check_subtasks:
            for sub in task.subtasks:
                sub.done = True
        if status == "done" and any(not sub.done for sub in task.subtasks):
            raise ValueError(f"Task '{task.id}' cannot be done while subtasks remain unchecked")
        task.status = status
        if status == "blocked":
            if approval_id is not None:
                task.approval_id = approval_id
        else:
            task.approval_id = None
        if notes is not None:
            task.notes = str(notes)
        if append_note:
            note_text = str(append_note)
            task.notes = f"{task.notes}\n{note_text}" if task.notes else note_text
    _sync_todo_state(todo, verified=verified)


def _toggle_subtask(todo, data, *, verified: bool = True):
    raw_ids = data.get("subtask_ids")
    subtask_ids = list(raw_ids) if raw_ids is not None else [data.get("subtask_id")]
    by_id = {sub.id: (task, sub) for task in todo.plan.tasks for sub in task.subtasks}
    targets = []
    for subtask_id in subtask_ids:
        if subtask_id not in by_id:
            raise ValueError(f"Unknown subtask ID: {subtask_id}")
        targets.append(by_id[subtask_id])
    done = bool(data["done"])
    affected_tasks: dict[str, object] = {}
    for task, sub in targets:
        sub.done = done
        affected_tasks[task.id] = task
    for task in affected_tasks.values():
        if all(s.done for s in task.subtasks) and task.status in (
            "pending",
            "in_progress",
            "blocked",
        ):
            task.status = "done"
            task.approval_id = None
        elif any(not s.done for s in task.subtasks) and task.status == "done":
            task.status = "in_progress"
    _sync_todo_state(todo, verified=verified)


def _release_approved_tasks(todo, is_approved) -> list[str]:
    """Resume blocked plan tasks whose approval satisfies `is_approved`; return their IDs."""
    released = []
    for task in todo.plan.tasks if todo.plan else []:
        if task.status == "blocked" and task.approval_id and is_approved(task.approval_id):
            task.status = "in_progress"
            task.approval_id = None
            released.append(task.id)
    return released


def _transition(todo, action, data, root, repo):
    verified = _is_snapshot_verified(repo)
    if action == "edit":
        _edit(todo, data)
    elif action == "draft":
        todo.draft = data.get("plan", {})
    elif action == "publish":
        _publish(todo, data.get("plan"), root, repo)
    elif action == "task_status" and todo.state in ("planned", "failed"):
        _update_task_status(todo, data, verified=verified)
    elif action == "subtask_toggle" and todo.state in ("planned", "failed"):
        _toggle_subtask(todo, data, verified=verified)
    elif action == "withdraw" and todo.state in ("planned", "failed"):
        todo.state = "new"
        todo.plan = None
        todo.completed_at = None
        todo.review_changes = False
    elif action == "complete" and todo.state == "planned":
        active = [t for t in todo.plan.tasks if t.status != "cancelled"]
        if not active or any(t.status != "done" for t in active):
            raise ValueError("All non-cancelled plan tasks must be done before completing a Todo")
        if not verified:
            raise ValueError(
                "Cannot complete Todo: run 'spec run' to verify the current snapshot first."
            )
        for ref in todo.plan.evidence:
            resolve_asset(root, todo, ref.path)
        todo.state = "completed"
        todo.completed_at = _now()
    elif action == "reopen" and todo.state == "completed":
        todo.state = "planned"
        todo.completed_at = None
    else:
        raise ValueError(f"Cannot {action} a {todo.state} Todo")


def _overview_entry(todo: TodoRecord, *, verified: bool = True) -> dict:
    """Project a TodoRecord onto a compact, scannable entry for the Overview feed."""
    if todo.state == "new":
        section = "new"
    elif todo.state in ("planned", "failed"):
        section = "in_progress"
    else:
        section = "completed"
    progress = plan_progress(todo.plan) if todo.plan else None
    counts = progress["status_counts"] if progress else {}
    current_task_title = ""
    blocked_approvals: list[str] = []
    if todo.plan:
        active = next((t for t in todo.plan.tasks if t.status == "in_progress"), None)
        current_task_title = active.title if active else ""
        blocked_approvals = list(
            dict.fromkeys(
                t.approval_id
                for t in todo.plan.tasks
                if t.status == "blocked" and t.approval_id
            )
        )
    notes_count = sum(1 for b in todo.blocks if not b.path and b.text.strip())
    media_count = sum(1 for b in todo.blocks if b.path)
    return {
        "id": todo.id,
        "title": todo.title,
        "state": todo.state,
        "section": section,
        "created_at": todo.created_at,
        "updated_at": todo.updated_at,
        "completed_at": todo.completed_at,
        "version": todo.version,
        "has_plan": todo.plan is not None,
        "progress_pct": progress["progress_pct"] if progress else 0,
        "done_tasks": counts.get("done", 0),
        "total_tasks": progress["total_tasks"] if progress else 0,
        "in_progress_tasks": counts.get("in_progress", 0),
        "blocked_tasks": counts.get("blocked", 0),
        "blocked_approvals": blocked_approvals,
        "failed_tasks": counts.get("failed", 0),
        "current_task_title": current_task_title,
        "completion_blocked": _completion_blocked_reason(todo, verified=verified),
        "notes_count": notes_count,
        "media_count": media_count,
    }


_SECTION_RANK = {"new": 0, "in_progress": 1, "completed": 2}


def _overview_sort_entries(entries: list[dict]) -> list[dict]:
    """Sort entries deterministically: new -> active/blocked/failed -> planned -> completed."""
    ordered = sorted(entries, key=lambda e: e["id"], reverse=True)
    ordered.sort(key=lambda e: e["updated_at"], reverse=True)
    ordered.sort(
        key=lambda e: (
            _SECTION_RANK[e["section"]],
            0
            if (
                e["section"] == "in_progress"
                and (
                    e["state"] == "failed"
                    or e["in_progress_tasks"] > 0
                    or e["blocked_tasks"] > 0
                )
            )
            else 1,
        )
    )
    return ordered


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
            return _dump(todo)

    def update_vectors(self) -> None:
        """Embed the texts that changed since the last search."""
        self.rag.text_vectors(todo_vectors_path(self.store)).update(todo_texts(self.store))

    def search(self, *args, **kwargs):
        return find_todos(self.store, self.rag, *args, **kwargs)

    def inbox(self, query="", states=None, mode="hybrid", *, limits=None, priorities=None) -> dict:
        """Search for the Todo page, by section: new Todos carry the user's priority.

        Agents use `search`, which never returns priorities.
        """
        found = self.search(query, states, mode, limit=sys.maxsize)
        with self.store.session() as db:
            levels = self.store.priorities(db)
        sections = inbox_sections(found.pop("items"), levels, limits=limits, priorities=priorities)
        return {**found, **sections}

    def set_priority(self, key: str, level: str) -> dict:
        """Store the user's priority for a new Todo without creating a revision."""
        if level not in Priorities:
            raise ValueError(f"Invalid priority: {level}")
        with self.store.session(write=True) as db:
            if self.store.read(db, key).state != "new":
                raise ValueError("Priority can be set only while a Todo is new")
            self.store.save_priority(db, key, level)
        return {"id": key, "priority": level}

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
                {
                    "number": a["number"],
                    "text": a["text"],
                    "ref": f"[Pin {a['number']}](#pin-{block['id']}-{a['number']})",
                }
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

    def _verified_for(self, todos: list[TodoRecord]) -> bool:
        """Check the snapshot, which reads the whole project, only if one of the Todos depends on it."""
        return not any(map(_waits_for_run, todos)) or _is_snapshot_verified(self.repo)

    def show(self, key, *, plan_only=False):
        with self.store.session() as db:
            todo = self.store.read(db, key)
        verified = self._verified_for([todo])
        if not plan_only:
            return _dump(todo, verified=verified)
        result = todo.model_dump(
            include={"id", "title", "revision", "version", "state", "plan", "review_changes"}
        )
        result["progress"] = plan_progress(todo.plan) if todo.plan else None
        result["completion_blocked"] = _completion_blocked_reason(todo, verified=verified)
        result["assets"] = (
            {r.path: todo.assets[r.path] for r in todo.plan.evidence} if todo.plan else {}
        )
        return result

    @staticmethod
    def compact_plan_update(
        result: dict,
        *,
        task_ids: list[str] | None = None,
        subtask_ids: list[str] | None = None,
    ) -> dict:
        """Project a plan mutation result onto a compact agent-friendly response."""
        plan = result.get("plan") or {}
        progress = result.get("progress") or {}
        compact_progress = dict(progress)
        compact_progress["tasks"] = [
            {k: t[k] for k in ("id", "status", "progress_pct", "done_subtasks", "total_subtasks")}
            for t in progress.get("tasks", [])
        ]
        payload = {
            "id": result["id"],
            "state": result["state"],
            "revision": result["revision"],
            "version": result["version"],
            "completion_blocked": result.get("completion_blocked"),
            "progress": compact_progress,
        }
        if task_ids is not None:
            metrics = {t["id"]: t for t in progress.get("tasks", [])}
            by_id = {t["id"]: t for t in plan.get("tasks", [])}
            wanted = dict.fromkeys(task_ids)
            payload["updated_tasks"] = [
                {
                    "id": tid,
                    "workflow_id": by_id[tid].get("workflow_id", ""),
                    "status": by_id[tid]["status"],
                    "approval_id": by_id[tid].get("approval_id"),
                    "spec_ids": list(by_id[tid].get("spec_ids") or []),
                    "notes": by_id[tid]["notes"],
                    "progress_pct": metrics[tid]["progress_pct"],
                    "done_subtasks": metrics[tid]["done_subtasks"],
                    "total_subtasks": metrics[tid]["total_subtasks"],
                    "unchecked_subtasks": metrics[tid]["total_subtasks"]
                    - metrics[tid]["done_subtasks"],
                }
                for tid in wanted
            ]
        if subtask_ids is not None:
            subs = {
                s["id"]: s["done"] for t in plan.get("tasks", []) for s in t.get("subtasks", [])
            }
            payload["updated_subtasks"] = [
                {"id": sid, "done": subs[sid]} for sid in dict.fromkeys(subtask_ids)
            ]
        return payload

    def plan_tasks(
        self, key, *, status: str | None = None, task_id: str | None = None, full: bool = False
    ) -> dict:
        """Inspect tasks, subtasks, and computed completion progress for a planned Todo."""
        if status is not None and status not in TaskStatuses:
            raise ValueError(f"Invalid task status: {status}")
        with self.store.session() as db:
            todo = self.store.read(db, key)
        verified = self._verified_for([todo])
        if not todo.plan:
            raise ValueError(f"Todo {key} has no published plan")
        if task_id is not None and all(t.id != task_id for t in todo.plan.tasks):
            raise ValueError(f"Unknown task ID: {task_id}")
        progress = plan_progress(todo.plan)
        by_id = {t["id"]: t for t in progress["tasks"]}
        rows = []
        for task in todo.plan.tasks:
            if task_id is not None and task.id != task_id:
                continue
            if status is not None and task.status != status:
                continue
            metric = by_id[task.id]
            entry = {
                "id": task.id,
                "title": task.title,
                "workflow_id": task.workflow_id,
                "status": task.status,
                "approval_id": task.approval_id,
                "spec_ids": list(task.spec_ids),
                "progress_pct": metric["progress_pct"],
                "done_subtasks": metric["done_subtasks"],
                "total_subtasks": metric["total_subtasks"],
                "subtasks": [s.model_dump(mode="json") for s in task.subtasks],
            }
            if full:
                entry.update(
                    description=task.description,
                    acceptance=list(task.acceptance),
                    verification=list(task.verification),
                    notes=task.notes,
                )
            rows.append(entry)
        return {
            "id": todo.id,
            "title": todo.title,
            "state": todo.state,
            "revision": todo.revision,
            "version": todo.version,
            "completion_blocked": _completion_blocked_reason(todo, verified=verified),
            "progress": _progress_summary(progress),
            "tasks": rows,
        }

    def next_plan_task(self, key: str) -> dict:
        """Return the active in_progress task, blocked task, or first pending task."""
        with self.store.session() as db:
            todo = self.store.read(db, key)
        verified = self._verified_for([todo])
        if not todo.plan:
            raise ValueError(f"Todo {key} has no published plan")
        progress = plan_progress(todo.plan)
        by_id = {t["id"]: t for t in progress["tasks"]}
        target = next((t for t in todo.plan.tasks if t.status == "in_progress"), None)
        if target is None:
            target = next((t for t in todo.plan.tasks if t.status == "blocked"), None)
        if target is None:
            target = next((t for t in todo.plan.tasks if t.status == "pending"), None)
        next_task = None
        if target is not None:
            metric = by_id[target.id]
            next_task = {
                "id": target.id,
                "title": target.title,
                "description": target.description,
                "workflow_id": target.workflow_id,
                "status": target.status,
                "approval_id": target.approval_id,
                "spec_ids": list(target.spec_ids),
                "progress_pct": metric["progress_pct"],
                "done_subtasks": metric["done_subtasks"],
                "total_subtasks": metric["total_subtasks"],
                "acceptance": list(target.acceptance),
                "verification": list(target.verification),
                "notes": target.notes,
                "subtasks": [s.model_dump(mode="json") for s in target.subtasks],
            }
        return {
            "id": todo.id,
            "title": todo.title,
            "state": todo.state,
            "revision": todo.revision,
            "version": todo.version,
            "completion_blocked": _completion_blocked_reason(todo, verified=verified),
            "progress": _progress_summary(progress),
            "next_task": next_task,
        }

    def overview_feed(
        self,
        *,
        loaded_ids: list[str] | None = None,
        limit: int = 45,
        include_new: bool = False,
        offset: int = 0,
    ) -> dict:
        """Return compact grouped Todos for the Overview infinite-scroll feed."""
        empty_counts = {"new": 0, "in_progress": 0, "completed": 0}
        if not self.store.path.exists():
            if loaded_ids is not None:
                return {
                    "retained": [],
                    "items": [],
                    "head": [],
                    "total": 0,
                    "new_count": 0,
                    "counts": empty_counts,
                }
            return {"items": [], "offset": 0, "total": 0, "new_count": 0, "counts": empty_counts}
        with self.store.session() as db:
            rows = db.execute("SELECT body FROM records ORDER BY updated DESC, id DESC").fetchall()
        todos = [TodoRecord.model_validate_json(row["body"]) for row in rows]
        verified = self._verified_for(todos)
        entries = [_overview_entry(todo, verified=verified) for todo in todos]
        counts = dict(empty_counts)
        for entry in entries:
            counts[entry["section"]] += 1
        sorted_entries = _overview_sort_entries(entries)
        ordered = [e for e in sorted_entries if include_new or e["section"] != "new"]
        if loaded_ids is not None:
            loaded_set = set(loaded_ids)
            retained = [e for e in ordered if e["id"] in loaded_set]
            unseen = [e for e in ordered if e["id"] not in loaded_set]
            return {
                "retained": retained,
                "items": unseen[:limit],
                "head": ordered[:limit],
                "total": len(ordered),
                "new_count": counts["new"],
                "counts": counts,
            }
        clamped = min(max(offset, 0), max(0, len(ordered) - 1))
        return {
            "items": ordered[clamped : clamped + limit],
            "offset": clamped,
            "total": len(ordered),
            "new_count": counts["new"],
            "counts": counts,
        }

    def tracked_spec_ids(self) -> set[str]:
        """Return spec IDs declared on in_progress or done tasks in open (planned/failed) Todos."""
        if not self.store.path.exists():
            return set()
        with self.store.session() as db:
            rows = db.execute(
                "SELECT body FROM records WHERE state IN ('planned', 'failed')"
            ).fetchall()
        tracked: set[str] = set()
        for row in rows:
            todo = TodoRecord.model_validate_json(row["body"])
            for task in todo.plan.tasks:
                if task.status in ("in_progress", "done"):
                    tracked.update(task.spec_ids)
        return tracked

    def complete_after_run(self, run_id: str) -> list[str]:
        """Complete every Todo that only waited for this passing run and return their IDs."""
        if not self.store.path.exists():
            return []
        completed: list[str] = []
        with self.store.session(write=True) as db:
            rows = db.execute("SELECT body FROM records WHERE state = 'planned' ORDER BY id").fetchall()
            for row in rows:
                todo = TodoRecord.model_validate_json(row["body"])
                if not _waits_for_run(todo):
                    continue
                _sync_todo_state(todo, verified=True)
                self._commit(db, todo, "complete", run_id)
                completed.append(todo.id)
        return completed

    def unblock_for_approval(self, approval_id: str, *, actor: str = "approval") -> list[dict]:
        """Auto-unblock blocked plan tasks in open Todos matching an approved APR-### ID."""
        if not self.store.path.exists():
            return []
        unblocked: list[dict] = []
        with self.store.session(write=True) as db:
            rows = db.execute(
                "SELECT body FROM records WHERE state IN ('planned', 'failed') ORDER BY id"
            ).fetchall()
            for row in rows:
                todo = TodoRecord.model_validate_json(row["body"])
                released = _release_approved_tasks(todo, lambda key: key == approval_id)
                if not released:
                    continue
                committed = self._commit(db, todo, "auto_unblock", actor)
                unblocked.append(
                    {
                        "todo_id": todo.id,
                        "task_ids": released,
                        "revision": committed["revision"],
                    }
                )
        return unblocked

    def active_plans(self) -> list[dict]:
        """Return planned or failed macro-tasks with at least one task currently in_progress."""
        if not self.store.path.exists():
            return []
        with self.store.session() as db:
            rows = db.execute(
                "SELECT body FROM records WHERE state IN ('planned', 'failed') ORDER BY updated DESC, id ASC"
            ).fetchall()
        active: list[dict] = []
        for row in rows:
            todo = TodoRecord.model_validate_json(row["body"])
            progress = plan_progress(todo.plan)
            if progress["status_counts"]["in_progress"] == 0:
                continue
            active_tasks = [t for t in progress["tasks"] if t["status"] == "in_progress"]
            active.append(
                {
                    "id": todo.id,
                    "title": todo.title,
                    "revision": todo.revision,
                    "version": todo.version,
                    "updated_at": todo.updated_at,
                    "problem": todo.plan.problem,
                    "outcome": todo.plan.outcome,
                    "progress": progress,
                    "active_tasks": active_tasks,
                    "tasks": progress["tasks"],
                    "linked_tasks": list(todo.tasks),
                    "linked_specs": list(todo.specs),
                }
            )
        return active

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
                _transition(todo, action, data, self.store.root, self.repo)
            return self._commit(db, todo, action, actor, dry_run)

    def _lets_work_go_on(self, approval_id: str) -> bool:
        """An approval does, and so does every decision about a conflict, a rejection too (S005)."""
        request = self.repo.get_approval(approval_id)
        if request is None:
            return False
        return request.status == ApprovalStatus.approved or (
            request.status == ApprovalStatus.rejected and request.action.operation == CONFLICT
        )

    def _commit(self, db, todo, action, actor, dry_run=False):
        todo.revision += 1
        todo.updated_at = _now()
        todo.activity.append(dict(actor=actor, action=action, at=todo.updated_at))
        # The approval listener runs once: a task blocked after the decision is released here.
        if _release_approved_tasks(todo, self._lets_work_go_on):
            todo.activity.append(dict(actor="approval", action="auto_unblock", at=todo.updated_at))
        checked = TodoRecord.model_validate(todo.model_dump(warnings=False))
        if not dry_run:
            self.store.save(db, checked)
        return _dump(checked, verified=self._verified_for([checked]))

    def upload(
        self, key, revision, operation, name, stream, *, replace="", actor="dashboard", layers="[]"
    ):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", operation):
            raise ValueError("Invalid upload ID")
        with self.store.session() as db:
            todo = self.store.read(db, key)
            if operation in todo.uploads:
                return _dump(todo)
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
