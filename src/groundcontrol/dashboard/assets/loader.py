"""Dedicated loader for dashboard CSS, JavaScript, and HTML template files."""

from __future__ import annotations

import json
from pathlib import Path
from string import Template

from groundcontrol.config.conventions import ACTIONS

ASSETS_ROOT = Path(__file__).resolve().parent
CSS_LAYER_FILES = ("tokens.css", "base.css", "layout.css", "components.css", "todos.css", "flows.css", "audits.css", "skills.css", "complexity.css", "actions.css")
_ASSET_CACHE: dict[tuple[str, ...], tuple[int, str]] = {}


def _read_asset(*parts: str) -> str:
    """Read a dashboard asset file, caching by `(parts, mtime_ns)` for live reload without server restart (APR-002)."""
    path = ASSETS_ROOT.joinpath(*parts)
    mtime_ns = path.stat().st_mtime_ns
    cached = _ASSET_CACHE.get(parts)
    if cached is not None and cached[0] == mtime_ns:
        return cached[1]
    content = path.read_text(encoding="utf-8")
    _ASSET_CACHE[parts] = (mtime_ns, content)
    return content


def load_stylesheet(filename: str) -> str:
    """Load a dedicated CSS stylesheet from `assets/css/`."""
    return _read_asset("css", filename)


def load_dashboard_styles() -> str:
    """Compose the ordered Baseline CSS cascade layers from dedicated stylesheets."""
    chunks = ["@layer tokens, base, layout, components;"]
    for filename in CSS_LAYER_FILES:
        chunks.append(_read_asset("css", filename))
    return "\n\n".join(chunks)


def load_script(filename: str) -> str:
    """Load a dedicated client-side JavaScript asset."""
    return _read_asset("js", filename)


def render_html_template(filename: str, **context: str) -> str:
    """Render an HTML template from `assets/html/` using safe `$key` substitution."""
    raw = _read_asset("html", filename)
    return Template(raw).substitute(**context)


def load_dashboard_head_html() -> str:
    """Build the `<style>` and `<script>` head block from dedicated CSS/JS files."""
    css = load_dashboard_styles()
    js = load_script("shortcuts.js")
    actions = json.dumps({kind: action._asdict() for kind, action in ACTIONS.items()})
    return f"<style>\n{css}\n</style>\n<script>\nwindow.GC_ACTIONS = {actions};\n{js}\n</script>"
