"""Static asset loader for CSS, JS, and HTML templates."""

from groundcontrol.dashboard.assets.loader import (
    load_dashboard_head_html,
    load_dashboard_styles,
    load_script,
    render_html_template,
)

__all__ = [
    "load_dashboard_head_html",
    "load_dashboard_styles",
    "load_script",
    "render_html_template",
]
