"""Dashboard stylesheet accessor backed by dedicated CSS asset files."""

from __future__ import annotations

from groundcontrol.dashboard.assets.loader import load_dashboard_head_html, load_dashboard_styles


def get_dashboard_css() -> str:
    """Return the composed modern Baseline CSS stylesheet wrapped in `<style>`."""
    return f"<style>\n{load_dashboard_styles()}\n</style>"


def get_dashboard_head() -> str:
    """Return the complete head HTML (CSS layers + client-side JS shortcuts)."""
    return load_dashboard_head_html()
