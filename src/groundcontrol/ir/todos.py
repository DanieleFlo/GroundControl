"""Shared validation and serialization for operational Todos."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Key = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]
ApprovalKey = Annotated[str, StringConstraints(pattern=r"^APR-\d+$")]
States = ("new", "planned", "failed", "completed")
Priorities = ("normal", "low")
TaskStatus = Literal["pending", "in_progress", "blocked", "done", "failed", "cancelled"]
TaskStatuses = ("pending", "in_progress", "blocked", "done", "failed", "cancelled")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(_Strict):
    path: Text
    caption: str = ""
    task_id: Key | None = None
    step: int | None = Field(None, ge=1)
    pin: int | None = Field(None, ge=1)
    seconds: float | None = Field(None, ge=0, allow_inf_nan=False)


class PlanSubtask(_Strict):
    id: Key
    title: Text
    done: bool = False


class PlanTask(_Strict):
    id: Key
    title: Text
    description: str = ""
    workflow_id: str = ""
    status: TaskStatus = "pending"
    approval_id: ApprovalKey | None = None
    spec_ids: list[Key] = Field(default_factory=list)
    acceptance: list[Text] = Field(min_length=1)
    verification: list[Text] = Field(min_length=1)
    notes: str = ""
    subtasks: list[PlanSubtask] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_subtasks(self):
        self.spec_ids = list(dict.fromkeys(self.spec_ids))
        prefix = f"{self.id}-"
        seen: set[str] = set()
        for sub in self.subtasks:
            if not sub.id.startswith(prefix) or len(sub.id) <= len(prefix):
                raise ValueError(f"Subtask ID '{sub.id}' must use prefix '{prefix}'")
            if sub.id in seen:
                raise ValueError("Subtask IDs must be unique")
            seen.add(sub.id)
        if self.status == "done" and any(not sub.done for sub in self.subtasks):
            raise ValueError(f"Task '{self.id}' cannot be done while subtasks remain unchecked")
        return self


class TodoPlan(_Strict):
    problem: Text
    outcome: Text
    tasks: list[PlanTask] = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    notes: str = ""

    @model_validator(mode="after")
    def check_tasks(self):
        task_ids: set[str] = set()
        sub_ids: set[str] = set()
        for task in self.tasks:
            if task.id in task_ids:
                raise ValueError("Task IDs must be unique")
            task_ids.add(task.id)
            for sub in task.subtasks:
                if sub.id in sub_ids:
                    raise ValueError("Subtask IDs must be unique")
                sub_ids.add(sub.id)
        return self


class _DraftSubtask(_Strict):
    id: str = ""
    title: str = ""
    done: bool = False


class _DraftTask(_Strict):
    id: str = ""
    title: str = ""
    description: str = ""
    workflow_id: str = ""
    status: TaskStatus = "pending"
    approval_id: str | None = None
    spec_ids: list[str] = Field(default_factory=list)
    acceptance: list[str] = Field(default_factory=list)
    verification: list[str] = Field(default_factory=list)
    notes: str = ""
    subtasks: list[_DraftSubtask] = Field(default_factory=list)


class _Draft(_Strict):
    problem: str = ""
    outcome: str = ""
    tasks: list[_DraftTask] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    notes: str = ""


def migrate_legacy_plan(
    raw: object, *, is_draft: bool = False, default_status: TaskStatus = "pending"
) -> object:
    """Upgrade legacy v1 flat-step plans into the v2 Macro-Task -> Task -> Subtask shape."""
    if not isinstance(raw, dict) or "steps" not in raw or "tasks" in raw:
        return raw
    steps = list(raw.get("steps") or [])
    legacy_acc = list(raw.get("acceptance") or [])
    legacy_ver = list(raw.get("verification") or [])
    default_acc = [] if is_draft else ["Satisfy plan criteria"]
    default_ver = [] if is_draft else ["Verify plan task"]
    tasks = [
        {
            "id": f"T{idx}",
            "title": step,
            "description": "",
            "workflow_id": "",
            "status": default_status,
            "approval_id": None,
            "spec_ids": [],
            "acceptance": list(legacy_acc) if legacy_acc else list(default_acc),
            "verification": list(legacy_ver) if legacy_ver else list(default_ver),
            "notes": "",
            "subtasks": [],
        }
        for idx, step in enumerate(steps, start=1)
    ]
    evidence = []
    for ref in raw.get("evidence") or []:
        if isinstance(ref, dict):
            item = dict(ref)
            step_num = item.get("step")
            if isinstance(step_num, int) and 1 <= step_num <= len(tasks) and not item.get("task_id"):
                item["task_id"] = f"T{step_num}"
            evidence.append(item)
        else:
            evidence.append(ref)
    return {
        "problem": raw.get("problem", ""),
        "outcome": raw.get("outcome", ""),
        "tasks": tasks,
        "evidence": evidence,
        "notes": raw.get("notes", ""),
    }


class _Annotation(_Strict):
    tool: Literal["Arrow", "Pen", "Box", "Highlight", "Pin", "Text", "Crop", "Eraser", "Extend"]
    size: int = Field(default=16, ge=1, le=128)
    font_size: int | None = Field(default=None, ge=6, le=256)
    family: Literal["sans-serif", "serif", "monospace"] = "sans-serif"
    bold: bool = False
    italic: bool = False
    underline: bool = False
    stroke: int | None = Field(default=None, ge=1, le=64)
    ink: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")
    points: list[tuple[float, float]] = Field(min_length=1)
    text: str = ""
    number: int = Field(default=1, ge=1)


class TodoBlock(_Strict):
    id: Key
    text: str = ""
    path: str = ""
    source: str = ""
    alt: str = ""
    annotations: list[_Annotation] = Field(default_factory=list)
    seconds: float | None = Field(None, ge=0, allow_inf_nan=False)


class TodoRecord(_Strict):
    id: Key
    title: Text
    state: Literal["new", "planned", "failed", "completed"] = "new"
    revision: int = 1
    created_at: str
    updated_at: str
    completed_at: str | None = None
    blocks: list[TodoBlock] = Field(default_factory=list)
    assets: dict[str, str] = Field(default_factory=dict)
    plan: TodoPlan | None = None
    draft: _Draft | None = None
    versions: list[TodoPlan] = Field(default_factory=list)
    version: int = 0
    review_changes: bool = False
    tasks: list[str] = Field(default_factory=list)
    specs: list[str] = Field(default_factory=list)
    activity: list[dict[str, str]] = Field(default_factory=list)
    uploads: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def upgrade_legacy_plans(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        upgraded = dict(data)
        if upgraded.get("plan") is not None:
            plan_default: TaskStatus = "done" if upgraded.get("state") == "completed" else "pending"
            upgraded["plan"] = migrate_legacy_plan(upgraded["plan"], default_status=plan_default)
        if upgraded.get("draft") is not None:
            upgraded["draft"] = migrate_legacy_plan(upgraded["draft"], is_draft=True)
        if isinstance(upgraded.get("versions"), list):
            upgraded["versions"] = [migrate_legacy_plan(v) for v in upgraded["versions"]]
        return upgraded

    @model_validator(mode="after")
    def check_state(self):
        if (self.state == "new") != (self.plan is None):
            raise ValueError("Invalid publication state")
        if self.plan is not None:
            has_failed = any(t.status == "failed" for t in self.plan.tasks)
            active = [t for t in self.plan.tasks if t.status != "cancelled"]
            all_done = bool(active) and all(t.status == "done" for t in active)
            if self.state == "completed" and not all_done:
                raise ValueError("All non-cancelled plan tasks must be done before completing a Todo")
            if self.state == "failed" and not has_failed:
                raise ValueError("Failed Todo must have at least one failed task")
            if self.state == "planned" and has_failed:
                raise ValueError("Todo with failed tasks must be in the failed state")
        if len({b.id for b in self.blocks}) != len(self.blocks):
            raise ValueError("Block IDs must be unique")
        return self
