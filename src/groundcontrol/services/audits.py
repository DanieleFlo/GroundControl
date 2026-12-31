"""Audit reminders: timers by elapsed time and change points that suggest an audit to the user."""

from collections.abc import Callable, Collection
from datetime import UTC, datetime

from groundcontrol.ir.audits import (
    POINT,
    AuditActivity,
    AuditReminder,
    AuditSettings,
    ChangeBaseline,
    ChangeEntry,
)
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.services.change_points import fingerprint_sources, score_changes
from groundcontrol.services.graph import GraphService
from groundcontrol.storage.audits import AuditStore
from groundcontrol.storage.local import LocalChange
from groundcontrol.storage.repository import SpecRepository

NOTIFICATION_KIND = "audit_due"
_SETTINGS = tuple(AuditSettings.model_fields)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _points(hundredths: int) -> float:
    return round(hundredths / POINT, 2)


def parse_moment(value: str | datetime) -> datetime:
    """Read a date or time; without a time zone it is local time."""
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value.strip())
    return moment.astimezone(UTC)


class AuditReminderService:
    """Shared operations of the dashboard and the CLI on audit reminders."""

    def __init__(
        self,
        repo: SpecRepository,
        graph: GraphService,
        approvals: ApprovalService,
        *,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.repo = repo
        self.graph = graph
        self.approvals = approvals
        self.clock = clock
        self.store = AuditStore(repo.project_root)

    # --- Reading ---

    def _view(self, reminder: AuditReminder, now: datetime, total: int) -> dict:
        """Add the state and progress of the timer to the stored settings."""
        seconds = max(0.0, (now - reminder.reset_at).total_seconds())
        changed = total - reminder.reset_total
        ratios = []
        if reminder.every_days is not None:
            ratios.append(seconds / (reminder.every_days * 86400))
        if reminder.every_points is not None:
            ratios.append(changed / (reminder.every_points * POINT))
        reached = reminder.limits_reached(now, total)
        postponed = reminder.is_postponed(now)
        return {
            **reminder.model_dump(mode="json", exclude={"activity", "reset_total", "notified_at"}),
            "state": "postponed" if postponed else "due" if reached else "waiting",
            "limits_reached": reached,
            "elapsed_days": int(seconds // 86400),
            "points": _points(changed),
            "progress": round(max(ratios), 4),
        }

    def list_reminders(self, *, due_only: bool = False) -> list[dict]:
        """List due reminders first, then those closest to a limit, then postponed ones."""
        now = self.clock()
        with self.store.session() as db:
            total = self.store.total(db)
            rows = [self._view(item, now, total) for item in self.store.reminders(db)]
        order = {"due": 0, "waiting": 1, "postponed": 2}
        rows.sort(key=lambda row: (order[row["state"]], -row["progress"], row["id"]))
        return [row for row in rows if row["state"] == "due"] if due_only else rows

    def due_summary(self) -> list[dict]:
        """Name the due reminders and why, for the agent's startup brief."""
        return [
            {"id": row["id"], "title": row["title"], "reason": self._reason(row)}
            for row in self.list_reminders(due_only=True)
        ]

    @staticmethod
    def _reason(view: dict) -> str:
        texts = {
            "days": f"{view['elapsed_days']} of {view['every_days']} days",
            "points": f"{view['points']:g} of {view['every_points']} change points",
        }
        return " and ".join(texts[name] for name in view["limits_reached"])

    def show(self, key: str) -> dict:
        """Return one reminder with its history and the changes counted since its last reset."""
        with self.store.session() as db:
            reminder = self.store.read(db, key)
            view = self._view(reminder, self.clock(), self.store.total(db))
            entries = self.store.changes_after(db, reminder.reset_total)
        view["activity"] = [item.model_dump(mode="json") for item in reversed(reminder.activity)]
        view["changes"] = [
            {
                "run_id": entry.run_id,
                "at": entry.at.isoformat(),
                "points": _points(entry.points),
                "items": [
                    {"kind": item.kind, "id": item.id, "points": _points(item.points)}
                    for item in entry.items
                ],
            }
            for entry in entries
        ]
        return view

    # --- Verified runs and notifications ---

    def after_run(
        self, run_id: str, *, passed: bool, invalidated: Collection[str], metrics: Collection[dict]
    ) -> None:
        """Count the changes of a passing run, then notify what became due."""
        if passed:
            self._record_changes(run_id, invalidated, metrics)
        self.notify_due()

    def _record_changes(
        self, run_id: str, invalidated: Collection[str], metrics: Collection[dict]
    ) -> None:
        after = ChangeBaseline(
            files=fingerprint_sources(self.repo, self.repo.list_bindings()),
            specs=self.repo.load_lockfile().spec_hashes,
        )
        policies = {key: value.effective for key, value in self.graph.effective_policies().items()}
        with self.store.session(write=True) as db:
            before = self.store.baseline(db)
            if before is not None:
                items = score_changes(
                    before, after, invalidated=invalidated, metrics=metrics, policies=policies
                )
                if items:
                    self.store.add_change(db, ChangeEntry(run_id=run_id, at=self.clock(), items=items))
            self.store.save_baseline(db, after)

    def _unannounced(self, db, now: datetime, total: int) -> list[AuditReminder]:
        return [
            item
            for item in self.store.reminders(db)
            if item.notified_at is None and item.is_due(now, total)
        ]

    def notify_due(self) -> list[str]:
        """Emit one notification for each reminder that became due and return their IDs."""
        now = self.clock()
        with self.store.session() as db:
            if not self._unannounced(db, now, self.store.total(db)):
                return []
        with self.store.session(write=True) as db:
            # Check again under the write lock: another tab or run may have announced them.
            total = self.store.total(db)
            announced = self._unannounced(db, now, total)
            for reminder in announced:
                self._announce(reminder, now, total)
                reminder.notified_at = now
                self.store.save(db, reminder)
        return [reminder.id for reminder in announced]

    def _announce(self, reminder: AuditReminder, now: datetime, total: int) -> None:
        reason = self._reason(self._view(reminder, now, total))
        self.approvals.emit_notification(
            kind=NOTIFICATION_KIND,
            severity="action_required",
            title=f"Audit suggested: {reminder.title}",
            message=f"{reminder.id} reached {reason} since its last reset. Consider running it.",
            entity_id=reminder.id,
        )

    # --- Changing ---

    def _settings(self, data: dict) -> AuditSettings:
        settings = AuditSettings.model_validate(data)
        available = {workflow.id for workflow in self.repo.list_workflows()}
        unknown = [key for key in settings.workflow_ids if key not in available]
        if unknown:
            raise ValueError(
                f"Unknown workflow: {', '.join(unknown)} (available: {', '.join(sorted(available))})"
            )
        return settings

    def create(self, data: dict, *, actor: str = "cli", dry_run: bool = False) -> dict:
        """Start a reminder whose time and points count from now."""
        settings = self._settings(data)
        now = self.clock()
        with self.store.session(write=not dry_run) as db:
            total = self.store.total(db)
            reminder = AuditReminder(
                **settings.model_dump(),
                id=self.store.next_id(db),
                created_at=now,
                updated_at=now,
                reset_at=now,
                reset_total=total,
                activity=[AuditActivity(at=now, actor=actor, action="create")],
            )
            if not dry_run:
                self.store.save(db, reminder)
                db.changes.append(LocalChange(reminder.id, reminder.title, "create"))
        return self._view(reminder, now, total)

    def _change(
        self, key: str, revision: int, action: str, changes: dict, actor: str, note: str = "", dry_run: bool = False
    ) -> dict:
        """Apply one revision-checked change and forget the notification of a reminder no longer due."""
        now = self.clock()
        with self.store.session(write=not dry_run) as db:
            total = self.store.total(db)
            current = self._current(db, key, revision)
            if action == "reset":
                changes = {"reset_at": now, "reset_total": total, "postponed_until": None}
            entry = AuditActivity(at=now, actor=actor, action=action, note=note)
            reminder = AuditReminder.model_validate(
                {
                    **current.model_dump(),
                    **changes,
                    "revision": current.revision + 1,
                    "updated_at": now,
                    "activity": [*current.activity, entry],
                }
            )
            still_due = reminder.is_due(now, total)
            if not still_due:
                reminder.notified_at = None
            if not dry_run:
                self.store.save(db, reminder)
                db.changes.append(LocalChange(reminder.id, reminder.title, action))
        if not still_due and not dry_run:
            self.approvals.mark_entity_notifications_read(NOTIFICATION_KIND, reminder.id)
        return self._view(reminder, now, total)

    def _current(self, db, key: str, revision: int) -> AuditReminder:
        reminder = self.store.read(db, key)
        if reminder.revision != revision:
            raise ValueError(f"Stale revision {revision} for {key}; current revision is {reminder.revision}")
        return reminder

    def edit(
        self, key: str, revision: int, data: dict, *, actor: str = "cli", dry_run: bool = False
    ) -> dict:
        """Change settings and keep the time and points already accumulated."""
        unknown = data.keys() - set(_SETTINGS)
        if unknown or not data:
            raise ValueError(f"Use one or more of: {', '.join(_SETTINGS)}")
        with self.store.session() as db:
            current = self._current(db, key, revision).model_dump(include=set(_SETTINGS))
        settings = self._settings({**current, **data})
        return self._change(key, revision, "edit", settings.model_dump(), actor, dry_run=dry_run)

    def postpone(self, key: str, revision: int, until: str | datetime, *, actor: str = "cli") -> dict:
        """Keep a reminder quiet until a future time while its counters keep growing."""
        moment = parse_moment(until)
        if moment <= self.clock():
            raise ValueError("Postpone to a time in the future")
        return self._change(key, revision, "postpone", {"postponed_until": moment}, actor)

    def reset(self, key: str, revision: int, *, note: str = "", actor: str = "cli") -> dict:
        """Restart time and points from zero, usually because the audit was done."""
        return self._change(key, revision, "reset", {}, actor, note)

    def delete(self, key: str, revision: int) -> dict:
        """Remove a reminder without ever reusing its ID."""
        with self.store.session(write=True) as db:
            reminder = self._current(db, key, revision)
            self.store.delete(db, key)
            db.changes.append(LocalChange(reminder.id, reminder.title, "delete"))
        self.approvals.mark_entity_notifications_read(NOTIFICATION_KIND, reminder.id)
        return {"id": reminder.id, "deleted": True}
