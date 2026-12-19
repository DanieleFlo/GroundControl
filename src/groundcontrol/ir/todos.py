"""Shared validation and serialization for operational Todos."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Key = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]
States = ("new", "planned", "completed")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(_Strict):
    path: Text
    caption: str = ""
    step: int | None = Field(None, ge=1)
    pin: int | None = Field(None, ge=1)
    seconds: float | None = Field(None, ge=0, allow_inf_nan=False)


class TodoPlan(_Strict):
    problem: Text
    outcome: Text
    steps: list[Text] = Field(min_length=1)
    acceptance: list[Text] = Field(min_length=1)
    verification: list[Text] = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    notes: str = ""


class _Draft(_Strict):
    problem: str = ""
    outcome: str = ""
    steps: list[str] = Field(default_factory=list)
    acceptance: list[str] = Field(default_factory=list)
    verification: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    notes: str = ""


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
    state: Literal["new", "planned", "completed"] = "new"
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

    @model_validator(mode="after")
    def check_state(self):
        if (self.state == "new") != (self.plan is None):
            raise ValueError("Invalid publication state")
        if len({b.id for b in self.blocks}) != len(self.blocks):
            raise ValueError("Block IDs must be unique")
        return self
