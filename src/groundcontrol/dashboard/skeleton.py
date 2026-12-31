"""First-paint layouts for the dashboard routes, using the same responsive grids as the pages."""

from nicegui import ui

from groundcontrol.config.locales.settings import SETTINGS_PAGES

# Route key, heading and ordered content regions. Detail routes share their parent layout.
_LAYOUTS = {
    "/": ("Project Overview", "overview-kpis pair tasks chart"),
    "/activity": ("Activity Log", "activity"),
    "/approvals": ("Approvals & Notifications", "approval"),
    "/specs": ("Specifications Explorer", "filters specification"),
    "/flows": ("Project Flows", "flow-table flow-strip diagram"),
    "/lean": ("Lean & Formal Explorer", "kpis filters source"),
    "/bindings": ("Code Bindings & Coverage", "kpis filters binding"),
    "/workflows": ("Agent Workflows", "diagram"),
    "/tasks": ("", "diagram activity activity"),
    "/todos": ("Todos", "filters tasks"),
    "/audits": ("Audit Reminders", "tasks"),
    "/skills": ("Skills", "document"),
    "/instructions": ("Instructions & Governance", "tabs filters records"),
    "/exclusions": ("Exclusions & Ignore Rules", "kpis rule tabs records"),
    "/verification": ("Verification & Runs", "chart run"),
    "/search": ("Unified Search & Documentation RAG", "search"),
    "/complexity": ("Code Complexity", "records"),
    "/docs": ("LLM Wiki & Documentation", "tabs document"),
    # One card for each section of a settings page.
    **{
        page.route: (page.title, " ".join(["records"] * (len(page.sections) or cards)))
        for page, cards in zip(SETTINGS_PAGES.values(), (1, 3, 2, 0, 0, 0, 0), strict=True)
    },
}


def _bar(size: str = "") -> None:
    ui.element("div").classes(f"gc-loading-bar {size}")


def _card(kind: str, rows: int = 3) -> None:
    with ui.element("div").classes(f"gc-card gc-placeholder gc-placeholder-{kind}"):
        _bar("gc-loading-caption")
        for _ in range(rows):
            _bar()


def _region(kind: str) -> None:
    if kind in {"kpis", "overview-kpis"}:
        with ui.element("div").classes({"kpis": "gc-kpi-grid", "overview-kpis": "gc-overview-kpis"}[kind]):
            for _ in range(6 if kind == "overview-kpis" else 4):
                _card(kind, 2)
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
                _card("detail", 6)
    elif kind == "tasks":
        with ui.element("div").classes("gc-card gc-placeholder gc-placeholder-tasks"):
            _bar("gc-loading-caption")
            for _ in range(4):
                with ui.element("div").classes("gc-loading-task"):
                    _bar()
                    _bar()
                    _bar()
    elif kind == "flow-strip":
        with ui.element("div").classes("gc-loading-strip"):
            for _ in range(3):
                _card(kind, 1)
    elif kind == "pair":
        with ui.element("div").classes("gc-overview-pair"):
            for _ in range(2):
                _card("activity", 5)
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
                if path != "/flows":
                    _bar("gc-loading-subtitle")
            if path not in {"/workflows", "/flows"}:
                _bar("gc-loading-actions")
        for region in regions.split():
            _region(region)
    return shell
