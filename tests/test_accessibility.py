"""Automated EU EN 301 549 / WCAG 2.1 Level AA contrast verification tests."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.accessibility import (
    _FORBIDDEN_CLASS_RE,
    RGBA,
    audit_dashboard_contrast,
    audit_dashboard_source_classes,
    composite_over,
    contrast_ratio,
    parse_css_color,
    parse_css_theme_tokens,
    relative_luminance,
)
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine


def test_wcag21_color_math_and_css_parser_edge_cases() -> None:
    """Verify exact W3C WCAG 2.1 luminance/contrast math, OKLCH conversion, and CSS color-mix parsing."""
    white = parse_css_color("white")
    black = parse_css_color("black")
    transparent = parse_css_color("transparent")

    assert white.to_hex() == "#ffffff"
    assert black.to_hex() == "#000000"
    assert transparent.a == 0.0
    assert relative_luminance(white) == pytest.approx(1.0, abs=1e-6)
    assert relative_luminance(black) == pytest.approx(0.0, abs=1e-6)
    assert contrast_ratio(black, white) == pytest.approx(21.0, abs=0.01)
    assert contrast_ratio(white, white) == pytest.approx(1.0, abs=0.01)

    # Canonical WCAG 2.1 AA boundary check (#767676 passes 4.5:1; #777777 fails)
    assert contrast_ratio(parse_css_color("#767676"), white) >= 4.5
    assert contrast_ratio(parse_css_color("#777777"), white) < 4.5

    # Hex 3, 6, 8 + rgb / rgba + oklch (percent and decimal L, with alpha)
    assert parse_css_color("#fff").to_hex() == "#ffffff"
    assert parse_css_color("#12345680").a == pytest.approx(128 / 255.0, abs=1e-3)
    assert parse_css_color("rgb(255, 0, 0)").to_hex() == "#ff0000"
    assert parse_css_color("rgba(0, 128, 255, 50%)").a == pytest.approx(0.5, abs=1e-3)
    oklch_semi = parse_css_color("oklch(0.55 0.15 260 / 0.5)")
    assert oklch_semi.a == pytest.approx(0.5, abs=1e-3)
    assert contrast_ratio(oklch_semi, white) > 1.0

    # Alpha compositing including double-transparent edge case
    assert composite_over(RGBA(0, 0, 0, 0), RGBA(0, 0, 0, 0)) == RGBA(0, 0, 0, 0)

    # color-mix() in both oklch and srgb with all weight combinations
    mix_oklch_both = parse_css_color("color-mix(in oklch, #000000 30%, #ffffff 70%)")
    mix_oklch_left = parse_css_color("color-mix(in oklch, #000000 20%, #ffffff)")
    mix_oklch_right = parse_css_color("color-mix(in oklch, #000000, #ffffff 80%)")
    mix_oklch_default = parse_css_color("color-mix(in oklch, #000000, #ffffff)")
    mix_srgb = parse_css_color("color-mix(in srgb, #000000 50%, #ffffff 50%)")
    mix_zero_alpha = parse_css_color("color-mix(in oklch, transparent 50%, transparent 50%)")
    assert mix_oklch_left.to_hex() == mix_oklch_right.to_hex()
    assert relative_luminance(mix_oklch_both) > relative_luminance(mix_oklch_default)
    assert mix_srgb.to_hex() == "#808080"
    assert mix_zero_alpha.a == 0.0

    # Invalid CSS expressions & malformed color-mix
    with pytest.raises(ValueError, match="Unsupported CSS color"):
        parse_css_color("not-a-color(1, 2)")
    with pytest.raises(ValueError, match="Invalid color-mix"):
        parse_css_color("color-mix(in oklch, #000)")

    # CSS variable errors: circular reference and undefined token
    with pytest.raises(ValueError, match="Circular CSS custom property"):
        parse_css_theme_tokens(":root { --a: var(--b); --b: var(--a); }")
    with pytest.raises(KeyError, match="Undefined CSS custom property"):
        parse_css_theme_tokens(":root { --a: var(--missing); }")


def test_algorithm_detects_dark_mode_inheritance_bug_and_missing_tokens() -> None:
    """Verify the algorithm catches CSS custom-property inheritance traps and missing tokens."""
    # Reproduce the exact dark-mode bug: derived `--gc-warning-soft` computed on `:root`
    # with white surface and NOT re-declared in `body.body--dark`, leaving white text on cream bg!
    broken_css = """
    :root {
      --gc-bg: #ffffff;
      --gc-surface: #ffffff;
      --gc-fg: #111111;
      --gc-warning: #d97706;
      --gc-warning-soft: color-mix(in oklch, var(--gc-warning) 14%, var(--gc-surface));
    }
    body.body--dark {
      --gc-bg: #111827;
      --gc-surface: #1f2937;
      --gc-fg: #f8fafc;
    }
    """
    report = audit_dashboard_contrast(broken_css)
    assert report["ok"] is False
    dark_alert_fail = next(
        f for f in report["failures"] if f.theme == "dark" and f.bg_token == "--gc-warning-soft"
    )
    assert dark_alert_fail.ratio < 2.0  # Unreadable white-on-cream caught automatically!

    # Semi-transparent background token composited over `--gc-surface`
    alpha_bg_css = """
    :root {
      --gc-surface: #ffffff;
      --gc-fg: #111111;
      --gc-bg: rgba(0, 0, 0, 0.05);
    }
    """
    alpha_rep = audit_dashboard_contrast(alpha_bg_css)
    canvas_chk = next(
        c for c in alpha_rep["checks"] if c.theme == "light" and c.name == "Primary text on page canvas"
    )
    assert canvas_chk.passed is True


def test_dashboard_tokens_comply_with_eu_en_301_549_wcag_21_aa() -> None:
    """Every Light and Dark theme token pair in `tokens.css` MUST pass EN 301 549 / WCAG 2.1 Level AA."""
    report = audit_dashboard_contrast()
    failures_summary = "\n".join(
        f"  [{f.theme}] {f.name}: {f.fg_token}({f.fg_hex}) on {f.bg_token}({f.bg_hex}) "
        f"= {f.ratio}:1 < {f.min_ratio}:1 ({f.standard})"
        for f in report["failures"]
    )
    assert report["ok"] is True, f"EN 301 549 / WCAG 2.1 AA contrast failures:\n{failures_summary}"
    assert report["total_checks"] == 70
    assert report["failed_count"] == 0


def test_dashboard_source_has_zero_unsafe_non_adaptive_tailwind_classes(tmp_path: Path) -> None:
    """All dashboard Python files must use theme-adaptive `gc-*` tokens, never hardcoded light-only Tailwind colors."""
    violations = audit_dashboard_source_classes()
    assert violations == [], f"Found non-adaptive Tailwind classes: {violations}"

    # Verify the scanner detects violations on synthetic bad source too
    bad_dir = tmp_path / "dash_bad"
    bad_dir.mkdir()
    (bad_dir / "page.py").write_text('ui.label("x").classes("bg-white text-slate-900")\n', encoding="utf-8")
    detected = audit_dashboard_source_classes(bad_dir)
    assert len(detected) == 2
    assert {d["token"] for d in detected} == {"bg-white", "text-slate-900"}


def test_e2e_rendered_pages_dark_mode_dom_accessibility_audit(tmp_path: Path) -> None:
    """Render all 11 dashboard pages in Dark Mode and verify zero elements carry forbidden low-contrast classes."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="A11yDemo", description="Accessibility verification")
    (tmp_path / "app_mod.py").write_text("def check() -> bool:\n    return True\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_app.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="A11y Project", scope="a11y")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Protected Contract",
        scope="a11y.core",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="EU compliance"),
        payload={"intent": "Guarantee high contrast in dark mode"},
    )
    eng.create_node(
        node_id="L001",
        kind=NodeKind.formal_model,
        title="Formal Contrast Model",
        scope="a11y.formal",
        parent_id="PRJ001",
        payload={"statement": "theorem aa : True := trivial"},
    )
    eng.bindings.register_binding("S001", "app_mod.py", "app_mod.check")
    apr_id = eng.update_node("S001", {"title": "Updated Protected Contract"}, rationale="Check dark diff")["approval_id"]
    task = eng.workflows.start_task("feature", "Verify dark contrast")
    run_rec = eng.compiler.run()
    eng.wiki.compile_wiki()
    eng.rebuild_indexes(semantic=False)

    routes = (
        "/",
        f"/approvals/{apr_id}",
        "/specs/S001",
        "/graph?impact=S001",
        "/lean/L001",
        "/bindings",
        f"/tasks/{task.id}",
        "/instructions",
        f"/runs/{run_rec.id}",
        "/search?q=Protected",
        "/docs?page=index.md",
    )

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            for route in routes:
                await user.open(route)
                # Activate Dark Mode on every page and audit every element's CSS class list
                with user.client:
                    for dm in list(user.find(ui.dark_mode).elements):
                        dm.enable()
                        assert dm.value is True

                for el in user.client.elements.values():
                    cls_str = " ".join(getattr(el, "_classes", []))
                    bad = _FORBIDDEN_CLASS_RE.findall(cls_str)
                    assert not bad, f"Route {route} rendered element {el.__class__.__name__} with unsafe classes {bad}"

    asyncio.run(scenario())
