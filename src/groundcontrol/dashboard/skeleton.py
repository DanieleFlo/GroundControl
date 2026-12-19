"""First-paint layouts for the dashboard routes, using the same responsive grids as the pages."""

from nicegui import ui

# Route key, heading and ordered content regions. Detail routes share their parent layout.
_LAYOUTS = {
    "/": ("Project Overview", "overview-kpis tasks chart activity"),
    "/approvals": ("Approvals & Notifications", "approval"),
    "/specs": ("Specifications Explorer", "filters specification"),
    "/graph": ("Knowledge Graph Explorer", "filters graph"),
    "/lean": ("Lean & Formal Explorer", "kpis filters source"),
    "/bindings": ("Code Bindings & Coverage", "kpis filters binding"),
    "/workflows": ("Workflows & Tasks", "form tasks diagram"),
    "/tasks": ("", "diagram activity activity"),
    "/todos": ("Todos", "filters tasks"),
    "/instructions": ("Instructions & Governance", "tabs filters records"),
    "/exclusions": ("Exclusions & Ignore Rules", "kpis rule tabs records"),
    "/verification": ("Verification & Runs", "chart run"),
    "/search": ("Unified Search & Documentation RAG", "search"),
    "/settings": ("Settings", "form records"),
    "/complexity": ("Code Complexity", "records"),
    "/docs": ("LLM Wiki & Documentation", "tabs document"),
}


def _bar(size: str = "") -> None:
    ui.element("div").classes(f"gc-loading-bar {size}")


def _card(kind: str, rows: int = 3) -> None:
    with ui.element("div").classes(f"gc-card gc-placeholder gc-placeholder-{kind}"):
        _bar("gc-loading-caption")
        for _ in range(rows):
            _bar()


def _region(kind: str) -> None:
    if kind in {"kpis", "pair", "overview-kpis"}:
        grid = {"kpis": "gc-kpi-grid", "overview-kpis": "gc-overview-kpis", "pair": "gc-diff-grid"}[kind]
        with ui.element("div").classes(grid):
            for _ in range(6 if kind == "overview-kpis" else 4 if kind == "kpis" else 2):
                _card(kind, 2 if kind != "pair" else 6)
    elif kind in {"filters", "tabs", "search", "form", "rule"}:
        with ui.element("div").classes(f"gc-loading-fields gc-fields-{kind}"):
            for _ in range({"tabs": 3, "rule": 6, "form": 3}.get(kind, 4)):
                _bar()
    elif kind in {"approval", "specification", "binding", "source", "document", "run"}:
        with ui.element("div").classes("gc-split-view"):
            width = "w-96" if kind == "binding" else "w-80"
            with ui.column().classes(f"{width} max-w-full shrink-0 gap-2 gc-master-pane"):
                for _ in range(5):
                    _card("item", 1 if kind == "document" else 2)
            with ui.column().classes("flex-1 min-w-0 w-full gap-3"):
                _card(kind, 4)
                if kind == "approval":
                    _region("pair")
                else:
                    _card("detail", 6)
    elif kind == "graph":
        with ui.element("div").classes("gc-split-view"):
            with ui.element("div").classes("gc-card gc-placeholder gc-placeholder-graph flex-1"):
                _bar()
            with ui.column().classes("w-[26rem] max-w-full shrink-0"):
                _card("inspector", 8)
    elif kind == "tasks":
        with ui.element("div").classes("gc-card gc-placeholder gc-placeholder-tasks"):
            _bar("gc-loading-caption")
            for _ in range(4):
                with ui.element("div").classes("gc-loading-task"):
                    _bar()
                    _bar()
                    _bar()
    elif kind in {"chart", "diagram"}:
        _card(kind, 1)
    else:
        _card(kind, 5)


def render_skeleton(path: str) -> ui.element:
    """Render a delayed, non-interactive preview within the actual header and navigation."""
    title, regions = _LAYOUTS.get(path, ("", "activity"))
    with ui.column().classes("gc-shell-main gap-4 gc-loading").props('aria-busy="true"') as shell:
        ui.label("Loading page").classes("sr-only").props('role="status"')
        with ui.row().classes("items-center justify-between w-full"):
            with ui.column().classes("gap-1 flex-1"):
                if title:
                    ui.label(title).classes("text-2xl font-bold gc-heading")
                else:
                    _bar("gc-loading-title")
                _bar("gc-loading-subtitle")
            if path != "/workflows":
                _bar("gc-loading-actions")
        for region in regions.split():
            _region(region)
    return shell
