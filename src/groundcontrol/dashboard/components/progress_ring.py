"""Reusable circular progress ring displaying a centered completion percentage."""

from __future__ import annotations

from nicegui import ui

_RING_TEXT_TONE = {
    "pending": "gc-muted",
    "in_progress": "gc-text-primary",
    "done": "gc-text-success",
    "failed": "gc-text-danger",
    "danger": "gc-text-danger",
}


def render_progress_ring(
    pct: int,
    *,
    tone: str = "in_progress",
    compact: bool = False,
    label: str = "Plan progress",
) -> None:
    """Render an accessible circular progress ring with centered numeric percentage."""
    clamped = max(0, min(100, int(pct)))
    ring_cls = (
        f"gc-progress-ring gc-ring-{tone} gc-progress-ring-sm"
        if compact
        else f"gc-progress-ring gc-ring-{tone}"
    )
    txt_cls = f"gc-progress-ring-label gc-tabular {_RING_TEXT_TONE.get(tone, 'gc-text-primary')}"
    with (
        ui.element("div")
        .classes(ring_cls)
        .style(f"--gc-ring-pct: {clamped}%;")
        .props(
            f'role="progressbar" aria-label="{label}" '
            f'aria-valuemin="0" aria-valuemax="100" aria-valuenow="{clamped}"'
        )
    ):
        with ui.element("div").classes("gc-progress-ring-inner"):
            ui.label(f"{clamped}%").classes(txt_cls)
