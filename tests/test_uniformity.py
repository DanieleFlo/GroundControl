"""Uniform actions and outcomes: Python tables against Lean, and counts of legacy exceptions (S064, S065)."""

from __future__ import annotations

import ast
import asyncio
import json
import re
from collections import Counter
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing import user_simulation

from groundcontrol.config.conventions import (
    ACTIONS,
    ERROR_OUTCOMES,
    EXIT_CODES,
    NOTIFICATION_TYPES,
    ActionKind,
    Outcome,
)
from groundcontrol.dashboard.actions import READ_ONLY_HINT, action_button
from groundcontrol.dashboard.assets.loader import load_dashboard_head_html, load_dashboard_styles

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = ROOT / "src/groundcontrol/dashboard"
CLI = ROOT / "src/groundcontrol/cli"
LEAN = (ROOT / "formal/GroundControl/Uniformity.lean").read_text(encoding="utf-8")
LEAN_CLI = (ROOT / "formal/GroundControl/Cli.lean").read_text(encoding="utf-8")

# Controls that S064 excludes by name, because they are not actions of the catalog: selectable rows and
# cards, favorites, tabs, plan dots, the diagram viewport, drop zone, pins, search results and drawing handles.
STRUCTURAL_CLASSES = {
    "gc-activity-filter",
    "gc-descent-crumb",
    "gc-descent-item",
    "gc-flow-btn",
    "gc-flow-card",
    "gc-flow-row-open",
    "gc-flow-star",
    "td-dot-link",
    "td-dropzone",
    "td-flow-step",
    "td-handle",
    "td-option",
    "td-pin-insert",
    "td-zoom",
}
# The navigation menu toggle of the header.
STRUCTURAL_PYTHON = {"layout.py": 1}

# (command, error code, exit code) that differed from the shared table before S065. Never add one.
LEGACY_EXIT_CODES = {
    ("apply", "BATCH_ERROR", 1),
    ("bind", "BIND_ERROR", 1),
    ("dashboard", "MISSING_OPTIONAL_DEPENDENCY", 3),
    ("edge.add", "INVALID_EDGE", 1),
    ("flow.benchmark", "NOT_FOUND", 2),
    ("flow.delete", "NOT_FOUND", 2),
    ("flow.show", "NOT_FOUND", 2),
    ("node.update", "VALIDATION_ERROR", 1),
    ("wiki.ingest", "INGEST_ERROR", 1),
}

_JS_BUTTON = re.compile(r"""<button\b(?:"[^"]*"|'[^']*'|[^'">])*>""")


def _calls(path: Path, name: str) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and ast.unparse(node.func) == name
    ]


def _unshared_buttons(root: Path) -> dict[str, int]:
    """Count buttons made without the shared control in Python and JavaScript files."""
    counts = {p: len(_calls(p, "ui.button")) for p in root.rglob("*.py") if p.name != "actions.py"}
    for path in root.rglob("*.js"):
        if "vendor" not in path.parts and path.name not in ("action_button.js", "icon_button.js"):
            tags = _JS_BUTTON.findall(path.read_text(encoding="utf-8"))
            counts[path] = sum(STRUCTURAL_CLASSES.isdisjoint(re.findall(r"[\w-]+", tag)) for tag in tags)
    return {path.relative_to(root).as_posix(): n for path, n in counts.items() if n}


def _failures(root: Path) -> tuple[set[str], set[tuple[str, str, int]]]:
    """Return unregistered error codes, and failures whose exit code differs from the shared table."""
    unknown, different = set(), set()
    for path in root.rglob("*.py"):
        for call in _calls(path, "fail_command"):
            options = {k.arg: k.value for k in call.keywords}
            code, error = options.get("code", ast.Constant(2)), options.get("error_code")
            if not isinstance(error, ast.Constant):
                continue  # Computed codes come from the services; see the ApprovalError test.
            if error.value not in ERROR_OUTCOMES:
                unknown.add(error.value)
            elif code.value != EXIT_CODES[ERROR_OUTCOMES[error.value]]:
                command = call.args[1]
                name = command.value if isinstance(command, ast.Constant) else path.stem
                different.add((name, error.value, code.value))
    return unknown, different


def _lean_cases(source: str, definition: str) -> dict[str, str]:
    """Read `| .a | .b => value` cases of one Lean definition."""
    body = source.split(f"def {definition} ", 1)[1].split("\n\n", 1)[0]
    return {
        name: value.strip().strip('"').lstrip(".")
        for names, value in re.findall(r"^  ((?:\| \.\w+\s*)+)=> (.+)$", body, re.MULTILINE)
        for name in re.findall(r"\.(\w+)", names)
    }


def test_no_new_button_outside_the_shared_control() -> None:
    assert _unshared_buttons(DASHBOARD) == STRUCTURAL_PYTHON


def test_a_new_page_button_is_detected(tmp_path: Path) -> None:
    (tmp_path / "page.py").write_text("ui.button('Copy')\naction_button(ActionKind.copy, f)\n", encoding="utf-8")
    (tmp_path / "page.js").write_text(
        '`<button :disabled="a > b">Go</button><button class="td-option">Todo</button>`',
        encoding="utf-8",
    )
    assert _unshared_buttons(tmp_path) == {"page.py": 1, "page.js": 1}


def test_catalog_icons_are_not_used_for_other_functions() -> None:
    """A drawing tool with the icon of an action, such as delete, must use the shared control instead."""
    catalog = {action.icon for action in ACTIONS.values()}
    for path in (DASHBOARD / "assets/js").glob("*.js"):
        tags = re.findall(r"""<icon-button\b(?:"[^"]*"|[^">])*>""", path.read_text(encoding="utf-8"))
        shown = {icon for tag in tags for icon in re.findall(r"""\bicon="(?:[^"]*')?(\w+)""", tag)}
        assert catalog.isdisjoint(shown), path.name


def test_javascript_gets_the_catalog_from_python() -> None:
    raw = re.search(r"window\.GC_ACTIONS = (\{.*\});", load_dashboard_head_html())
    assert json.loads(raw[1]) == {kind: action._asdict() for kind, action in ACTIONS.items()}
    source = (DASHBOARD / "assets/js/action_button.js").read_text(encoding="utf-8")
    assert "window.GC_ACTIONS[this.kind]" in source
    for path in (DASHBOARD / "assets/js").glob("*.js"):
        kinds = re.findall(r"""<action-button\b[^>]*?\bkind="(\w+)\"""", path.read_text(encoding="utf-8"))
        assert set(kinds) <= set(ACTIONS), path.name


def test_no_new_divergent_exit_code(tmp_path: Path) -> None:
    unknown, different = _failures(CLI)
    assert unknown == set()
    assert different == LEGACY_EXIT_CODES

    (tmp_path / "new.py").write_text(
        "fail_command(ctx, 'new.show', 'm', error_code='NOT_FOUND')\n"
        "fail_command(ctx, 'new.show', 'm', error_code='SURPRISE')\n",
        encoding="utf-8",
    )
    assert _failures(tmp_path) == ({"SURPRISE"}, {("new.show", "NOT_FOUND", 2)})


def test_approval_error_codes_are_registered() -> None:
    source = (ROOT / "src/groundcontrol/services/approvals.py").read_text(encoding="utf-8")
    codes = set(re.findall(r'ApprovalError\(\s*"([A-Z_]+)"', source))
    assert codes
    assert codes <= ERROR_OUTCOMES.keys()


def test_tables_equal_the_lean_model() -> None:
    roles, icons = _lean_cases(LEAN, "ActionKind.role"), _lean_cases(LEAN, "ActionKind.icon")
    reads = {k for k, v in _lean_cases(LEAN, "ActionKind.effect").items() if v == "readView"}
    assert {k.value for k in ActionKind} == {k.value for k in ACTIONS} == roles.keys()
    for kind, action in ACTIONS.items():
        assert (action.role, action.icon) == (roles[kind], icons[kind])
        assert action.changes_data == (kind not in reads)
        assert action.label

    def lean_name(outcome: Outcome) -> str:
        head, *rest = outcome.split("_")
        return head + "".join(map(str.capitalize, rest))

    codes, tones = _lean_cases(LEAN_CLI, "CliOutcome.toExitCode"), _lean_cases(LEAN, "outcomeTone")
    assert {lean_name(o): str(c) for o, c in EXIT_CODES.items()} == codes
    assert {lean_name(o): t for o, t in NOTIFICATION_TYPES.items()} == tones


def test_each_role_has_one_style() -> None:
    css = load_dashboard_styles()
    for role in {action.role for action in ACTIONS.values()}:
        assert len(re.findall(rf"^\s*\.gc-action\.gc-action-{role} \{{", css, re.MULTILINE)) == 1


@pytest.mark.parametrize("read_only", [False, True])
def test_shared_button_looks_and_behaves_the_same(read_only: bool) -> None:
    clicked: list[str] = []

    async def scenario() -> None:
        async with user_simulation() as user:

            @ui.page("/uniform")
            def page() -> None:
                for name in ("first", "second"):
                    action_button(ActionKind.copy, lambda n=name: clicked.append(n), read_only=read_only)
                    action_button(ActionKind.delete, lambda n=name: clicked.append(n), read_only=read_only)
                action_button(
                    ActionKind.copy, lambda: clicked.append("icon"),
                    label='Copy "ID"', icon_only=True, read_only=read_only,
                )

            await user.open("/uniform")
            buttons = sorted(user.find(ui.button).elements, key=lambda b: b.id)
            copies, deletes = [buttons[0], buttons[2]], [buttons[1], buttons[3]]
            for pair in (copies, deletes):
                looks = Counter((tuple(b.classes), b.text, b.props["icon"], b.enabled) for b in pair)
                assert len(looks) == 1
            assert "gc-action-quiet" in copies[0].classes
            assert "gc-action-danger" in deletes[0].classes
            assert all(b.enabled for b in copies)
            assert all(b.enabled is not read_only for b in deletes)
            assert buttons[4].text == ""
            assert buttons[4].props["aria-label"] == 'Copy "ID"'
            hints = [t.text for t in user.find(ui.tooltip).elements]
            assert hints.count(READ_ONLY_HINT) == (2 if read_only else 0)
            assert 'Copy "ID"' in hints
            user.find("Copy").click()

    asyncio.run(scenario())
    assert len(clicked) == 1
