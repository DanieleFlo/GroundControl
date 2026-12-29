"""Validation and serialization of audit reminders and the change ledger."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
AuditKey = Annotated[str, StringConstraints(pattern=r"^AUD-\d{4,}$")]
# Points are stored as integer hundredths, so that sums and limits compare exactly.
POINT = 100


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AuditSettings(_Strict):
    """The part of a reminder that the user and the agent write."""

    title: Text
    prompt: Text
    workflow_ids: list[Text] = Field(min_length=1)
    every_days: int | None = Field(None, ge=1, le=3650)
    every_points: int | None = Field(None, ge=1, le=1_000_000)

    @field_validator("workflow_ids")
    @classmethod
    def drop_repeated_workflows(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))

    @model_validator(mode="after")
    def check_limits(self):
        if self.every_days is None and self.every_points is None:
            raise ValueError("Set a limit in days, in change points, or both")
        return self


class AuditActivity(_Strict):
    at: datetime
    actor: str
    action: str
    note: str = ""


class AuditReminder(AuditSettings):
    """One recurring audit with its own timer."""

    id: AuditKey
    revision: int = 1
    created_at: datetime
    updated_at: datetime
    reset_at: datetime
    reset_total: int = Field(0, ge=0)
    postponed_until: datetime | None = None
    notified_at: datetime | None = None
    activity: list[AuditActivity] = Field(default_factory=list)

    def is_postponed(self, now: datetime) -> bool:
        return self.postponed_until is not None and now < self.postponed_until

    def limits_reached(self, now: datetime, total: int) -> list[str]:
        """Name each configured limit reached since the last reset."""
        reached = []
        if self.every_days is not None and (now - self.reset_at).total_seconds() >= self.every_days * 86400:
            reached.append("days")
        if self.every_points is not None and total - self.reset_total >= self.every_points * POINT:
            reached.append("points")
        return reached

    def is_due(self, now: datetime, total: int) -> bool:
        return bool(self.limits_reached(now, total)) and not self.is_postponed(now)


class ChangeItem(_Strict):
    kind: Literal["file", "spec"]
    id: str
    points: int = Field(ge=0)


class ChangeEntry(_Strict):
    """What one verified run changed, and what it was worth."""

    run_id: str
    at: datetime
    items: list[ChangeItem] = Field(min_length=1)

    @property
    def points(self) -> int:
        return sum(item.points for item in self.items)


class ChangeBaseline(_Strict):
    """Fingerprints of the last recorded run."""

    files: dict[str, str] = Field(default_factory=dict)
    specs: dict[str, str] = Field(default_factory=dict)
