"""Shared dashboard context and status helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from groundcontrol.services.activity_feed import ActivityFeed
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.shared_reads import LiveCheck, SharedReports


@dataclass
class DashboardContext:
    project_root: Path
    read_only: bool = False

    def __post_init__(self) -> None:
        self.activity = ActivityFeed(self.project_root)
        self.live = LiveCheck(self.engine, read_only=self.read_only, activity=self.activity.marker)
        self.reports = SharedReports(self.engine)

    def engine(self) -> GroundControlEngine:
        return GroundControlEngine(self.project_root, wait_for_model=False)


_CONTEXT = DashboardContext(project_root=Path.cwd(), read_only=False)


def configure_context(project_root: Path | str, *, read_only: bool = False) -> DashboardContext:
    global _CONTEXT
    _CONTEXT = DashboardContext(project_root=Path(project_root).resolve(), read_only=read_only)
    return _CONTEXT


def get_context() -> DashboardContext:
    return _CONTEXT
