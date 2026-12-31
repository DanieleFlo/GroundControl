"""Sections of the Todo page: one per state, each with its first rows and its real totals."""

from groundcontrol.config.ui.preferences import TASK_BATCH_SIZE
from groundcontrol.ir.todos import Priorities, States


def _visible_rows(rows: list[dict], levels: dict[str, str], wanted: set[str]):
    """Give each new Todo its priority and leave out the levels that were not chosen."""
    for row in rows:
        if row["state"] == "new":
            row = {**row, "priority": "low" if levels.get(row["id"]) == "low" else "normal"}
            if row["priority"] not in wanted:
                continue
        yield row


def _section(state: str, rows: list[dict], limit: int) -> dict:
    """Cut one section after moving its Low Todos to the end."""
    low = [row for row in rows if row.get("priority") == "low"]
    others = [row for row in rows if row.get("priority") != "low"]
    return {
        "state": state,
        "count": len(rows),
        "low_count": len(low),
        "items": (others + low)[:limit],
    }


def inbox_sections(
    rows: list[dict],
    levels: dict[str, str],
    *,
    limits: dict[str, int] | None = None,
    priorities: list[str] | None = None,
) -> dict:
    """Group ranked rows by state. `limits` says how many rows of a state the page wants.

    Asking again with a higher limit returns the same rows first, so loading more and refreshing
    are the same request.
    """
    wanted = set(priorities or Priorities)
    limits = limits or {}
    if wanted - set(Priorities) or set(limits) - set(States):
        raise ValueError("Invalid priority or state")
    if any(type(limit) is not int or limit < 1 for limit in limits.values()):
        raise ValueError("Invalid section limit")
    visible = list(_visible_rows(rows, levels, wanted))
    sections = [
        _section(
            state,
            [row for row in visible if row["state"] == state],
            limits.get(state, TASK_BATCH_SIZE),
        )
        for state in States
    ]
    return {"count": len(visible), "sections": sections}
