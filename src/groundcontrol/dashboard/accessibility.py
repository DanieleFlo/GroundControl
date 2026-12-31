"""Automated EU EN 301 549 / WCAG 2.1 AA color contrast verification engine.

Implements exact OKLCH -> OKLab -> linear sRGB -> sRGB conversion, CSS `color-mix()`
evaluation, Porter-Duff alpha compositing, CSS custom-property cascade simulation
(catching `:root` vs `body.body--dark` inheritance bugs), and W3C WCAG 2.1 relative
luminance & contrast ratio auditing across both Light and Dark dashboard themes.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from groundcontrol.dashboard.assets.loader import load_stylesheet

# European Accessibility Act (EAA) / EN 301 549 -> WCAG 2.1 Level AA thresholds
WCAG_AA_NORMAL_TEXT = 4.5
WCAG_AA_LARGE_TEXT = 3.0
WCAG_AA_UI_COMPONENT = 3.0
WCAG_AAA_NORMAL_TEXT = 7.0

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_RGB_RE = re.compile(
    r"^rgba?\(\s*([\d.]+)\s*[,\s]\s*([\d.]+)\s*[,\s]\s*([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)$"
)
_OKLCH_RE = re.compile(
    r"^oklch\(\s*([\d.]+%?)\s+([\d.]+)\s+([\d.]+)(?:\s*/\s*([\d.]+%?))?\s*\)$"
)
_COLOR_MIX_RE = re.compile(r"^color-mix\(\s*in\s+(oklab|oklch|srgb)\s*,\s*(.+)\)$")
_VAR_RE = re.compile(r"var\(\s*(--[a-zA-Z0-9_-]+)\s*\)")
_DECL_RE = re.compile(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;]+);")
_FORBIDDEN_CLASS_RE = re.compile(
    r"\b("
    r"bg-white|bg-slate-\d+|bg-indigo-\d+|bg-amber-\d+|bg-rose-\d+|bg-emerald-\d+|"
    r"text-slate-(?:400|500|600|700|800|900)|"
    r"text-indigo-(?:500|600|700|800|900)|"
    r"text-amber-(?:500|600|700|800|900)|"
    r"text-rose-(?:500|600|700|800|900)|"
    r"text-emerald-(?:500|600|700|800|900)|"
    r"border-slate-\d+|border-indigo-\d+|border-amber-\d+|border-rose-\d+"
    r")\b"
)


@dataclass(frozen=True)
class RGBA:
    """sRGB color with channels in [0.0, 1.0]."""

    r: float
    g: float
    b: float
    a: float = 1.0

    def to_hex(self) -> str:
        ri = round(max(0.0, min(1.0, self.r)) * 255)
        gi = round(max(0.0, min(1.0, self.g)) * 255)
        bi = round(max(0.0, min(1.0, self.b)) * 255)
        return f"#{ri:02x}{gi:02x}{bi:02x}"


@dataclass(frozen=True)
class ContrastCheck:
    """Single audited foreground-on-background contrast check."""

    theme: str
    name: str
    fg_token: str
    bg_token: str
    fg_hex: str
    bg_hex: str
    ratio: float
    min_ratio: float
    passed: bool
    standard: str


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _srgb_channel_to_linear(c: float) -> float:
    c = _clamp01(c)
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb_channel(c: float) -> float:
    c = _clamp01(c)
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def oklch_to_rgba(lightness: float, chroma: float, hue_deg: float, alpha: float = 1.0) -> RGBA:
    """Convert OKLCH (L in [0,1], C >= 0, H in degrees) to gamut-clamped sRGB RGBA."""
    h_rad = math.radians(hue_deg)
    a = chroma * math.cos(h_rad)
    b = chroma * math.sin(h_rad)

    l_ = lightness + 0.3963377774 * a + 0.2158037573 * b
    m_ = lightness - 0.1055613458 * a - 0.0638541728 * b
    s_ = lightness - 0.0894841775 * a - 1.2914855480 * b

    l_cubed = l_ ** 3
    m_cubed = m_ ** 3
    s_cubed = s_ ** 3

    r_lin = +4.0767416621 * l_cubed - 3.3077115913 * m_cubed + 0.2309699292 * s_cubed
    g_lin = -1.2684380046 * l_cubed + 2.6097574011 * m_cubed - 0.3413193965 * s_cubed
    b_lin = -0.0041960863 * l_cubed - 0.7034186147 * m_cubed + 1.7076147010 * s_cubed

    return RGBA(
        r=_linear_to_srgb_channel(r_lin),
        g=_linear_to_srgb_channel(g_lin),
        b=_linear_to_srgb_channel(b_lin),
        a=_clamp01(alpha),
    )


def rgba_to_oklab(color: RGBA) -> tuple[float, float, float]:
    """Convert sRGB RGBA to OKLab (L, a, b) for accurate `color-mix(in oklch, ...)`."""
    r = _srgb_channel_to_linear(color.r)
    g = _srgb_channel_to_linear(color.g)
    b = _srgb_channel_to_linear(color.b)

    l_val = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_val = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_val = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = math.cbrt(max(0.0, l_val))
    m_ = math.cbrt(max(0.0, m_val))
    s_ = math.cbrt(max(0.0, s_val))

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    A = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return L, A, B


def oklab_to_rgba(L: float, A: float, B: float, alpha: float = 1.0) -> RGBA:
    """Convert OKLab (L, a, b) back to gamut-clamped sRGB RGBA."""
    c = math.hypot(A, B)
    h = math.degrees(math.atan2(B, A)) % 360.0
    return oklch_to_rgba(L, c, h, alpha=alpha)


def composite_over(fg: RGBA, bg: RGBA) -> RGBA:
    """Alpha-composite foreground over opaque or semi-transparent background."""
    out_a = fg.a + bg.a * (1.0 - fg.a)
    if out_a <= 0.0:
        return RGBA(0.0, 0.0, 0.0, 0.0)
    r = (fg.r * fg.a + bg.r * bg.a * (1.0 - fg.a)) / out_a
    g = (fg.g * fg.a + bg.g * bg.a * (1.0 - fg.a)) / out_a
    b = (fg.b * fg.a + bg.b * bg.a * (1.0 - fg.a)) / out_a
    return RGBA(_clamp01(r), _clamp01(g), _clamp01(b), _clamp01(out_a))


def relative_luminance(color: RGBA) -> float:
    """Compute W3C WCAG 2.1 / EN 301 549 relative luminance in [0.0, 1.0]."""
    r = _srgb_channel_to_linear(color.r)
    g = _srgb_channel_to_linear(color.g)
    b = _srgb_channel_to_linear(color.b)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: RGBA, bg: RGBA) -> float:
    """Compute exact WCAG 2.1 contrast ratio between `fg` (composited over `bg`) and `bg`."""
    effective_fg = composite_over(fg, bg) if fg.a < 1.0 else fg
    l1 = relative_luminance(effective_fg)
    l2 = relative_luminance(bg)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _parse_alpha(raw: str | None) -> float:
    if raw is None:
        return 1.0
    s = raw.strip()
    if s.endswith("%"):
        return _clamp01(float(s[:-1]) / 100.0)
    return _clamp01(float(s))


def _split_top_level_comma(expr: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    start = 0
    for idx, ch in enumerate(expr):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(expr[start:idx].strip())
            start = idx + 1
    parts.append(expr[start:].strip())
    return parts


def _split_color_and_weight(part: str) -> tuple[str, float | None]:
    match = re.match(r"^(.+?)\s+([\d.]+)%$", part.strip())
    if match:
        return match.group(1).strip(), float(match.group(2)) / 100.0
    return part.strip(), None


def _mix_oklch(c1: RGBA, w1: float, c2: RGBA, w2: float, out_alpha: float) -> RGBA:
    """Mix two colors in polar OKLCH along the shorter hue arc.

    A gray such as `oklch(100% 0 0)` counts as hue 0, as browsers do for the dashboard tokens, so
    the audit sees the same hue shift. Only a fully transparent color takes the hue of the other.
    """
    (L1, C1, H1), (L2, C2, H2) = (_rgba_to_oklch(color) for color in (c1, c2))
    if c1.a == 0.0:
        H1 = H2
    elif c2.a == 0.0:
        H2 = H1
    arc = (H2 - H1 + 180.0) % 360.0 - 180.0
    return oklch_to_rgba(
        (L1 * c1.a * w1 + L2 * c2.a * w2) / out_alpha,
        (C1 * c1.a * w1 + C2 * c2.a * w2) / out_alpha,
        (H1 + arc * w2) % 360.0,
        alpha=out_alpha,
    )


def _rgba_to_oklch(color: RGBA) -> tuple[float, float, float]:
    """Convert a color to OKLCH, giving grays hue 0."""
    L, a, b = rgba_to_oklab(color)
    chroma = math.hypot(a, b)
    return L, chroma, math.degrees(math.atan2(b, a)) % 360.0 if chroma > 1e-4 else 0.0


def parse_css_color(expr: str) -> RGBA:
    """Parse a CSS color expression (`#hex`, `rgb()`, `oklch()`, `color-mix()`, `transparent`)."""
    s = expr.strip()
    low = s.lower()
    if low == "transparent":
        return RGBA(0.0, 0.0, 0.0, 0.0)
    if low == "white":
        return RGBA(1.0, 1.0, 1.0, 1.0)
    if low == "black":
        return RGBA(0.0, 0.0, 0.0, 1.0)

    hex_match = _HEX_RE.match(s)
    if hex_match:
        h = hex_match.group(1)
        if len(h) == 3:
            r, g, b = (int(ch * 2, 16) / 255.0 for ch in h)
            return RGBA(r, g, b, 1.0)
        if len(h) == 6:
            return RGBA(
                int(h[0:2], 16) / 255.0,
                int(h[2:4], 16) / 255.0,
                int(h[4:6], 16) / 255.0,
                1.0,
            )
        return RGBA(
            int(h[0:2], 16) / 255.0,
            int(h[2:4], 16) / 255.0,
            int(h[4:6], 16) / 255.0,
            int(h[6:8], 16) / 255.0,
        )

    rgb_match = _RGB_RE.match(low)
    if rgb_match:
        return RGBA(
            _clamp01(float(rgb_match.group(1)) / 255.0),
            _clamp01(float(rgb_match.group(2)) / 255.0),
            _clamp01(float(rgb_match.group(3)) / 255.0),
            _parse_alpha(rgb_match.group(4)),
        )

    oklch_match = _OKLCH_RE.match(low)
    if oklch_match:
        l_raw = oklch_match.group(1)
        L = float(l_raw[:-1]) / 100.0 if l_raw.endswith("%") else float(l_raw)
        C = float(oklch_match.group(2))
        H = float(oklch_match.group(3))
        alpha = _parse_alpha(oklch_match.group(4))
        return oklch_to_rgba(L, C, H, alpha=alpha)

    mix_match = _COLOR_MIX_RE.match(low)
    if mix_match:
        space = mix_match.group(1)
        items = _split_top_level_comma(mix_match.group(2))
        if len(items) != 2:
            raise ValueError(f"Invalid color-mix expression: {expr!r}")
        c1_str, p1 = _split_color_and_weight(items[0])
        c2_str, p2 = _split_color_and_weight(items[1])
        c1 = parse_css_color(c1_str)
        c2 = parse_css_color(c2_str)
        if p1 is None and p2 is None:
            p1, p2 = 0.5, 0.5
        elif p1 is None and p2 is not None:
            p1 = 1.0 - p2
        elif p2 is None and p1 is not None:
            p2 = 1.0 - p1
        assert p1 is not None and p2 is not None
        total = p1 + p2
        w1 = p1 / total if total > 0 else 0.5
        w2 = p2 / total if total > 0 else 0.5
        out_alpha = _clamp01(c1.a * w1 + c2.a * w2)
        if out_alpha <= 0.0:
            return RGBA(0.0, 0.0, 0.0, 0.0)
        if space == "srgb":
            return RGBA(
                _clamp01((c1.r * c1.a * w1 + c2.r * c2.a * w2) / out_alpha),
                _clamp01((c1.g * c1.a * w1 + c2.g * c2.a * w2) / out_alpha),
                _clamp01((c1.b * c1.a * w1 + c2.b * c2.a * w2) / out_alpha),
                out_alpha,
            )
        if space == "oklch":
            return _mix_oklch(c1, w1, c2, w2, out_alpha)
        # Premultiplied OKLab interpolation for CSS Color 5 `color-mix(in oklab, ...)`
        L1, A1, B1 = rgba_to_oklab(c1)
        L2, A2, B2 = rgba_to_oklab(c2)
        L = (L1 * c1.a * w1 + L2 * c2.a * w2) / out_alpha
        A = (A1 * c1.a * w1 + A2 * c2.a * w2) / out_alpha
        B = (B1 * c1.a * w1 + B2 * c2.a * w2) / out_alpha
        return oklab_to_rgba(L, A, B, alpha=out_alpha)

    raise ValueError(f"Unsupported CSS color expression: {expr!r}")


def _extract_selector_block(css_text: str, selector: str) -> dict[str, str]:
    """Extract `--var: value;` declarations inside a specific CSS selector block."""
    pattern = re.compile(re.escape(selector) + r"\s*\{([^{}]*)\}", re.DOTALL)
    decls: dict[str, str] = {}
    for match in pattern.finditer(css_text):
        for var_name, raw_val in _DECL_RE.findall(match.group(1)):
            decls[var_name.strip()] = raw_val.strip()
    return decls


def _resolve_token_map(raw_decls: dict[str, str], inherited: dict[str, str] | None = None) -> dict[str, str]:
    """Resolve `var(--x)` references within a scope, matching real CSS custom property inheritance."""
    # Start from already-computed inherited values (e.g. `:root` values inherited by `body.body--dark`).
    # Crucially, tokens NOT re-declared in `raw_decls` keep their parent's computed value,
    # faithfully reproducing the CSS inheritance trap if derived tokens are omitted in dark mode.
    combined_raw = dict(inherited or {})
    combined_raw.update(raw_decls)

    resolved: dict[str, str] = {}

    def resolve_one(name: str, stack: set[str]) -> str:
        if name in resolved:
            return resolved[name]
        if name in stack:
            raise ValueError(f"Circular CSS custom property reference: {name}")
        raw = combined_raw.get(name)
        if raw is None:
            raise KeyError(f"Undefined CSS custom property: {name}")
        stack.add(name)
        val = _VAR_RE.sub(lambda m: resolve_one(m.group(1), stack), raw)
        stack.remove(name)
        resolved[name] = val
        return val

    for key in combined_raw:
        resolve_one(key, set())
    return resolved


def parse_css_theme_tokens(css_text: str) -> dict[str, dict[str, RGBA]]:
    """Parse `:root` (light) and `body.body--dark` (dark) color tokens from `tokens.css`."""
    light_raw = _extract_selector_block(css_text, ":root")
    dark_raw = _extract_selector_block(css_text, "body.body--dark")

    light_resolved = _resolve_token_map(light_raw)
    dark_resolved = _resolve_token_map(dark_raw, inherited=light_resolved)

    result: dict[str, dict[str, RGBA]] = {"light": {}, "dark": {}}
    for theme_name, resolved_map in (("light", light_resolved), ("dark", dark_resolved)):
        for var_name, val in resolved_map.items():
            try:
                result[theme_name][var_name] = parse_css_color(val)
            except ValueError:
                # Non-color tokens (e.g. `--gc-radius-md: 10px`, `--gc-transition`) are skipped.
                continue
    return result


# Authoritative matrix of all semantic foreground/background combinations that MUST satisfy
# European Accessibility Act (EAA) / EN 301 549 / WCAG 2.1 Level AA in BOTH Light and Dark themes.
CONTRAST_REQUIREMENTS: list[tuple[str, str, str, float, str]] = [
    # Core text on core surfaces (WCAG 2.1 SC 1.4.3 — Normal Text >= 4.5:1)
    ("Primary text on page canvas", "--gc-fg", "--gc-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Primary text on card surface", "--gc-fg", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Primary text on subtle surface", "--gc-fg", "--gc-surface-subtle", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Muted text on page canvas", "--gc-fg-muted", "--gc-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Muted text on card surface", "--gc-fg-muted", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Muted text on subtle surface", "--gc-fg-muted", "--gc-surface-subtle", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    # Links and semantic text accents
    ("Link text on page canvas", "--gc-link", "--gc-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Link text on card surface", "--gc-link", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Link text on subtle surface", "--gc-link", "--gc-surface-subtle", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Active nav text on primary-soft", "--gc-primary-text", "--gc-primary-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Primary text on primary-soft", "--gc-fg", "--gc-primary-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Muted text on primary-soft", "--gc-fg-muted", "--gc-primary-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Success text on card surface", "--gc-success-text", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Success text on success-soft", "--gc-success-text", "--gc-success-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Muted text on success-soft", "--gc-fg-muted", "--gc-success-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Primary text on success-soft (diff add)", "--gc-fg", "--gc-success-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Warning text on card surface", "--gc-warning-text", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Warning text on warning-soft", "--gc-warning-text", "--gc-warning-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Primary text on warning-soft (alert)", "--gc-fg", "--gc-warning-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Muted text on warning-soft (alert)", "--gc-fg-muted", "--gc-warning-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Danger text on card surface", "--gc-danger-text", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Danger text on danger-soft", "--gc-danger-text", "--gc-danger-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Muted text on danger-soft", "--gc-fg-muted", "--gc-danger-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Primary text on danger-soft (diff del)", "--gc-fg", "--gc-danger-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    # Header bar
    ("Header text on header bg", "--gc-header-fg", "--gc-header-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Header muted text on header bg", "--gc-header-muted", "--gc-header-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    # Filled buttons & status badges (WCAG 2.1 SC 1.4.3 — Normal Text >= 4.5:1)
    ("Primary button text on primary bg", "--gc-on-primary", "--gc-primary", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Badge positive text on bg", "--gc-badge-positive-fg", "--gc-badge-positive-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Badge negative text on bg", "--gc-badge-negative-fg", "--gc-badge-negative-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Badge warning text on bg", "--gc-badge-warning-fg", "--gc-badge-warning-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Badge info text on bg", "--gc-badge-info-fg", "--gc-badge-info-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Badge neutral text on bg", "--gc-badge-neutral-fg", "--gc-badge-neutral-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Badge protected text on bg", "--gc-badge-protected-fg", "--gc-badge-protected-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Badge mutable text on bg", "--gc-badge-mutable-fg", "--gc-badge-mutable-bg", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    # Live Activity: links and type names on the background of their row
    ("Link text on warning-soft", "--gc-link", "--gc-warning-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Link text on success-soft", "--gc-link", "--gc-success-soft", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Approval event text on card surface", "--gc-pending-text", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Documentation event text on card surface", "--gc-badge-mutable-bg", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    ("Todo event text on card surface", "--gc-primary-text", "--gc-surface", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
    # Non-text UI components & focus indicators (WCAG 2.1 SC 1.4.11 >= 3.0:1)
    ("Strong border on card surface", "--gc-border-strong", "--gc-surface", WCAG_AA_UI_COMPONENT, "EN 301 549 / WCAG 2.1 AA (1.4.11)"),
    ("Focus ring on card surface", "--gc-focus-ring", "--gc-surface", WCAG_AA_UI_COMPONENT, "EN 301 549 / WCAG 2.1 AA (1.4.11)"),
    ("Focus ring on page canvas", "--gc-focus-ring", "--gc-bg", WCAG_AA_UI_COMPONENT, "EN 301 549 / WCAG 2.1 AA (1.4.11)"),
    ("Live capture badge text on danger bg", "--gc-bg", "--gc-danger", WCAG_AA_NORMAL_TEXT, "EN 301 549 / WCAG 2.1 AA (1.4.3)"),
]


def audit_dashboard_contrast(css_text: str | None = None) -> dict[str, Any]:
    """Run full EN 301 549 / WCAG 2.1 AA contrast audit on Light and Dark dashboard themes."""
    source = css_text if css_text is not None else load_stylesheet("tokens.css")
    themes = parse_css_theme_tokens(source)
    checks: list[ContrastCheck] = []
    failures: list[ContrastCheck] = []

    for theme_name in ("light", "dark"):
        tokens = themes[theme_name]
        for label, fg_tok, bg_tok, min_ratio, standard in CONTRAST_REQUIREMENTS:
            if fg_tok not in tokens or bg_tok not in tokens:
                chk = ContrastCheck(
                    theme=theme_name,
                    name=label,
                    fg_token=fg_tok,
                    bg_token=bg_tok,
                    fg_hex="MISSING",
                    bg_hex="MISSING",
                    ratio=0.0,
                    min_ratio=min_ratio,
                    passed=False,
                    standard=standard,
                )
            else:
                bg_raw = tokens[bg_tok]
                # If a surface token itself has alpha < 1, composite it over `--gc-surface`
                bg_effective = (
                    composite_over(bg_raw, tokens["--gc-surface"])
                    if bg_raw.a < 1.0 and "--gc-surface" in tokens
                    else bg_raw
                )
                fg_effective = composite_over(tokens[fg_tok], bg_effective)
                ratio = round(contrast_ratio(fg_effective, bg_effective), 2)
                chk = ContrastCheck(
                    theme=theme_name,
                    name=label,
                    fg_token=fg_tok,
                    bg_token=bg_tok,
                    fg_hex=fg_effective.to_hex(),
                    bg_hex=bg_effective.to_hex(),
                    ratio=ratio,
                    min_ratio=min_ratio,
                    passed=ratio >= min_ratio,
                    standard=standard,
                )
            checks.append(chk)
            if not chk.passed:
                failures.append(chk)

    return {
        "ok": len(failures) == 0,
        "standard": "EN 301 549 v3.2.1 / WCAG 2.1 Level AA",
        "total_checks": len(checks),
        "failed_count": len(failures),
        "checks": checks,
        "failures": failures,
    }


def audit_dashboard_source_classes(dashboard_dir: Path | None = None) -> list[dict[str, Any]]:
    """Scan dashboard Python files for non-theme-adaptive Tailwind color classes."""
    root = dashboard_dir or Path(__file__).resolve().parent
    violations: list[dict[str, Any]] = []
    for py_file in sorted(root.rglob("*.py")):
        if py_file.name == "accessibility.py":
            continue
        for lineno, line in enumerate(py_file.read_text(encoding="utf-8").splitlines(), start=1):
            for match in _FORBIDDEN_CLASS_RE.finditer(line):
                violations.append(
                    {
                        "file": py_file.relative_to(root).as_posix(),
                        "line": lineno,
                        "token": match.group(1),
                    }
                )
    return violations
