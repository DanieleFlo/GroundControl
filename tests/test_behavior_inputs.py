"""S076 checks: values, configuration and other files that change behavior without changing code."""

from __future__ import annotations

import ast
import asyncio
import json
import shutil
import subprocess

import pytest
from nicegui import ui
from nicegui.testing.user_interaction import UserInteraction
from nicegui.testing.user_simulation import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.config.project.behavior import holds_secrets
from groundcontrol.dashboard.app import register_all_pages
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import BindingStatus, ExclusionKind, NodeKind
from groundcontrol.services.behavior import FileAnswer
from groundcontrol.services.config_files import (
    SectionResolver,
    TextFileResolver,
    _toml_spans,
    place_of,
    share_place,
)
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.python_values import module_values
from groundcontrol.storage import project_files
from groundcontrol.storage.project_files import list_project_files

PYPROJECT = """\
# Settings of the shop
[project]
name = "shop"
description = "A shop"

[project.scripts]
shop = "shop.app:main"

[tool.shop]
limit = 5
"""


def spec(engine, node_id):
    statement = f"The shop SHALL follow {node_id}."
    return engine.create_node(
        node_id=node_id,
        kind=NodeKind.spec,
        title=f"Rule {node_id}",
        payload={
            "intent": statement,
            "requirements": [{"id": "R01", "pattern": "ubiquitous", "statement": statement}],
            "scenarios": [{"name": "Case", "given": "a user", "when": "it runs", "then": "it works", "and_also": []}],
        },
    )


def configure(engine, **changes):
    config = engine.repo.load_config()
    engine.repo.save_config(config.model_copy(update=changes))


def write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8", newline="")


@pytest.fixture
def shop(tmp_path):
    """A project whose limit, scripts and settings are the only things worth a specification."""
    write(tmp_path, {"src/shop/defaults.py": "LIMIT = 5\n", "pyproject.toml": PYPROJECT})
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shop")
    configure(engine, required_coverage_paths=["src/shop"], require_neighbor_review=False)
    for node_id in ("S001", "S002", "S003"):
        spec(engine, node_id)
    return engine


def link_all(engine):
    engine.bindings.register_binding("S001", "src/shop/defaults.py", "shop.defaults:values")
    engine.bindings.register_binding("S002", "pyproject.toml", "project")
    engine.bindings.register_binding("S003", "pyproject.toml", "tool.shop")


def answers(engine):
    return {result.path: result.answer.value for result in engine.behavior.results()}


def values(source, module="m"):
    return {symbol["qualified_name"]: symbol for symbol in module_values(ast.parse(source), module)}


# --- Values of a Python module -------------------------------------------------------------------


@pytest.mark.parametrize("source", [
    "",
    '"""Only words."""\nimport os\nfrom os import path\n__all__ = ["f"]\n\ndef f():\n    X = 1\n\nclass A:\n    y = 2\n',
    "limit: int\n",
    "if True:\n    import os\nelse:\n    def f(): ...\n",
    "try:\n    import os\nexcept ImportError:\n    pass\n",
])
def test_modules_where_nothing_worth_a_link_runs(source):
    assert values(source) == {}


def test_every_kind_of_assignment_is_a_named_value():
    found = values(
        "A = 1\nB: int = 2\nC = D = 3\nE, (F, *G) = 1, (2, 3)\nH = [1]\nH += [2]\n_private = 4\n"
        "if A:\n    I = 1\nelse:\n    I = 2\ntry:\n    J = 1\nexcept ValueError:\n    J = 2\n"
        "match A:\n    case 1:\n        K = 1\n"
    )
    names = [*"ABCDEFGH", "_private", "I", "J", "K"]
    assert list(found) == ["m:values", *(f"m.{name}" for name in names)]
    assert found["m:values"]["parts"] == [f"m.{name}" for name in names]
    assert (found["m.H"]["lineno"], found["m.H"]["end_lineno"]) == (5, 6)
    assert (found["m.I"]["lineno"], found["m.I"]["end_lineno"]) == (8, 11)


def test_a_call_has_no_name_so_the_single_values_are_not_enough():
    found = values("A = 1\nregister(A)\n")
    assert found["m:values"]["parts"] == []
    assert "m.A" in found


def test_a_definition_keeps_its_name(shop):
    source = "try:\n    from fast import run\nexcept ImportError:\n    run = None\n\ndef run():\n    return 1\n"
    write(shop.project_root, {"src/shop/run.py": source})
    assert "shop.run.run" not in values(source, "shop.run")
    record = shop.bindings.register_binding("S001", "src/shop/run.py", "run")
    assert (record.kind, record.line_start) == ("function", 6)


@pytest.mark.parametrize("before, after, changes", [
    ("LIMIT = 5\n", "# Why five\nLIMIT  =  5\n", False),
    ("LIMIT = 5\n\ndef f():\n    return 1\n", "def f():\n    return 2\n\nLIMIT = 5\n", False),
    ("LIMIT = 5\nif LIMIT:\n    def f():\n        return 1\n    x = 1\n",
     "LIMIT = 5\nif LIMIT:\n    def f():\n        return 2\n    x = 1\n", False),
    ("LIMIT = 5\n", "LIMIT = 500\n", True),
    ("LIMIT = 5\n", "LIMIT = 5\nLIMIT = 6\n", True),
    ("if DEBUG:\n    x = 1\n", "if not DEBUG:\n    x = 1\n", True),
])
def test_only_what_runs_changes_the_fingerprint(shop, before, after, changes):
    def fingerprint(source):
        write(shop.project_root, {"src/shop/defaults.py": source})
        record = shop.bindings.register_binding("S001", "src/shop/defaults.py", "shop.defaults:values")
        assert record.status == BindingStatus.resolved
        return record.source_hash, record.ast_hash

    assert (fingerprint(before) != fingerprint(after)) is changes


def test_the_preview_shows_the_values_without_the_code_between_them(shop):
    write(shop.project_root, {"src/shop/defaults.py": "LIMIT = 5\n\ndef f():\n    return 1\n\nSIZE = (\n    1,\n)\n"})
    record = shop.bindings.register_binding("S001", "src/shop/defaults.py", "shop.defaults:values")
    shown = shop.bindings.read_binding_preview(record)["content"]
    assert shown.split("\n") == ["   1 | LIMIT = 5", "     | ...", "   6 | SIZE = (", "   7 |     1,", "   8 | )"]
    write(shop.project_root, {"src/shop/defaults.py": "def f(): ...\n"})
    assert "def f()" in shop.bindings.read_binding_preview(record)["content"]
    value = shop.bindings.register_binding("S001", "pyproject.toml", "tool.shop")
    assert "limit = 5" in shop.bindings.read_binding_preview(value)["content"]


# --- TOML, JSON and other text -------------------------------------------------------------------


def sections(source, name="a.toml"):
    found = SectionResolver().discover(source, name)
    assert found[0]["kind"] == "config" and found[0]["qualified_name"] == name
    return {symbol["qualified_name"]: symbol for symbol in found[1:]}


def test_toml_sections_and_their_lines():
    found = sections(
        'title = "x"\nsite."a.b".c = 1\n\n[tool.shop]  # comment\nlist = [\n  1,\n]\ntext = """\n[not.a.table]\n"""\n'
        "\n[[tool.shop.rows]]\nid = 1\n\n[[tool.shop.rows]]\nid = 2\n\n[tool.other]\n"
    )
    lines = {name: (symbol["lineno"], symbol["end_lineno"]) for name, symbol in found.items()}
    assert lines == {
        "title": (1, 1), "site": (2, 2), 'site."a.b"': (2, 2), 'site."a.b".c': (2, 2), "tool": (4, 18),
        "tool.shop": (4, 16), "tool.shop.list": (5, 7), "tool.shop.text": (8, 10), "tool.shop.rows": (12, 16),
        "tool.other": (18, 18),
    }
    assert found["tool.shop"]["parts"] == ["tool.shop.list", "tool.shop.text", "tool.shop.rows"]


def test_json_sections_and_their_lines():
    found = sections('\ufeff{\n  "a": {"b": [\n    {"x": "}"}\n  ]},\n  "c, \\"d\\"": 1\n}\n', "a.json")
    lines = {name: (symbol["lineno"], symbol["end_lineno"]) for name, symbol in found.items()}
    assert lines == {"a": (2, 4), "a.b": (2, 4), '"c, \\"d\\""': (5, 5)}


@pytest.mark.parametrize("name, source", [("a.toml", ""), ("a.json", "[1, 2]"), ("a.json", "3"), ("a.json", "{}")])
def test_files_without_sections(name, source):
    assert sections(source, name) == {}


def test_an_unfinished_statement_is_never_guessed():
    with pytest.raises(ValueError, match="Unfinished"):
        _toml_spans("a = [\n")


def config_hashes(name, source):
    resolver = SectionResolver()
    return [resolver.fingerprint("", symbol) for symbol in resolver.discover(source, name)]


@pytest.mark.parametrize("name, before, after, same", [
    ("a.toml", "[t]\na = 1\nb = 2\n", "# note\n[t]\nb = 2 # two\na = 1\n", True),
    ("a.toml", "d = 2026-01-01\n", "d = 2026-01-02\n", False),
    ("a.toml", "a = 1\n", 'a = "1"\n', False),
    ("a.json", '{"a": 1, "b": 2}', '{\n "b": 2,\n "a": 1\n}\n', True),
    ("a.json", '{"a": [1, 2]}', '{"a": [2, 1]}', False),
])
def test_only_parsed_values_count(name, before, after, same):
    assert (sorted(config_hashes(name, before)) == sorted(config_hashes(name, after))) is same


def test_other_text_counts_as_a_whole():
    def fingerprint(text):
        (symbol,) = TextFileResolver().discover(text, "Dockerfile")
        assert (symbol["kind"], symbol["language"]) == ("file", "text")
        return TextFileResolver().fingerprint(text, symbol)

    assert fingerprint("a:\n  b\n") == fingerprint("a:  \r\n  b\r\n\r\n")
    assert fingerprint("a:\n  b\n") != fingerprint("a:\nb\n")


def test_binding_a_section_a_file_and_a_wrong_name(shop):
    write(shop.project_root, {"Dockerfile": "FROM scratch\n", "bad.json": "{", "bytes.dat": ""})
    (shop.project_root / "bytes.dat").write_bytes(b"\xff\xfe\x00")
    bind = shop.bindings.register_binding
    assert (bind("S001", "pyproject.toml", "tool.shop.limit").line_start) == 10
    whole = bind("S001", "Dockerfile", "Dockerfile")
    assert (whole.kind, whole.status, whole.line_end) == ("file", BindingStatus.resolved, 1)
    wrong = bind("S001", "pyproject.toml", "tool.shp")
    assert wrong.status == BindingStatus.missing and wrong.candidates[0] == "tool.shop"
    assert bind("S001", "bad.json", "a").status == BindingStatus.error
    assert bind("S001", "bytes.dat", "bytes.dat").status == BindingStatus.error
    assert "Closest: tool.shop" in " ".join(d["suggested_action"] for d in shop.compiler.inspect()["diagnostics"])
    assert bind("S001", "../outside.toml", "a").status == BindingStatus.missing
    before = bind("S001", "pyproject.toml", "tool").source_hash
    write(shop.project_root, {"pyproject.toml": PYPROJECT.replace("\n", "\r\n")})
    assert bind("S001", "pyproject.toml", "tool").source_hash == before


# --- Secrets -------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", [".env", "app/.env.local", ".ENV", ".env.", ".env ", "app\\.env", "server.pem", "id_rsa"])
def test_secret_files_are_never_read(shop, name):
    assert holds_secrets(name)
    with pytest.raises(ValueError, match="never read"):
        shop.bindings.register_binding("S001", name, name)
    preview = shop.bindings.read_source_preview(name)
    assert not preview["ok"] and "never read" in preview["error"]
    assert shop.bindings.discover_file_symbols(name) == []


@pytest.mark.parametrize("name", [".env.example", ".env.sample", "environment.py", "keys.py"])
def test_example_files_can_be_read(name):
    assert not holds_secrets(name)


def test_a_binding_to_a_secret_from_an_older_version_is_not_read(shop):
    write(shop.project_root, {".env": "TOKEN=1\n", "notes.txt": "a\n"})
    record = shop.bindings.register_binding("S001", "notes.txt", "notes.txt")
    record.path = ".env"
    shop.repo.save_binding(record)
    snapshot, token = shop.repo.compute_snapshot(), shop.repo.compute_state_token()
    assert shop.bindings.resolve_binding(record).status == BindingStatus.missing
    write(shop.project_root, {".env": "TOKEN=22\n"})
    assert (shop.repo.compute_snapshot(), shop.repo.compute_state_token()) == (snapshot, token)


# --- Which files need an answer ------------------------------------------------------------------


def test_every_file_has_one_answer(shop):
    write(shop.project_root, {
        "README.md": "x", "LICENSE": "x", "tests/test_a.py": "A = 1\n", "docs/guide.txt": "x", "formal/A.lean": "x",
        ".env": "A=1", "rules.dat": "x", "uv.lock": "x", "src/shop/words.txt": "x", "src/shop/empty.py": "",
        "src/shop/__init__.py": '"""Shop."""\n', "src/shop/_hidden.py": "def f(): ...\n",
        "src/shop/code.py": "def f(): ...\n", "src/shop/skip.py": "# groundcontrol: ignore-file\nA = 1\n",
        "src/shop/fast.c": "int f(void) { return 1; }\n", "bad.json": "{", "package.json": "{", "tools/a.py": "A = 1\n",
    })
    found = answers(shop)
    assert found == {
        "README.md": "not_behavior", "LICENSE": "not_behavior", "tests/test_a.py": "not_behavior",
        "docs/guide.txt": "not_behavior", "formal/A.lean": "not_behavior", ".env": "not_behavior",
        "rules.dat": "undecided", "uv.lock": "missing", "src/shop/words.txt": "missing",
        "src/shop/empty.py": "not_behavior", "src/shop/__init__.py": "not_behavior",
        "src/shop/_hidden.py": "missing", "src/shop/code.py": "missing", "src/shop/skip.py": "not_behavior",
        "src/shop/fast.c": "undecided", "bad.json": "undecided", "package.json": "undecided", "tools/a.py": "undecided",
        "src/shop/defaults.py": "missing", "pyproject.toml": "missing",
    } | {path: found[path] for path in found if path.startswith((".agents", "AGENTS", ".gitignore", "docs/"))}
    summary = shop.behavior.summary()
    assert sum(summary[answer.value] for answer in FileAnswer) == summary["files_found"] == len(found)
    commands = {link["path"]: link["command"] for link in summary["missing_links"]}
    assert commands["src/shop/defaults.py"] == (
        'spec bind <SPEC_ID> --path "src/shop/defaults.py" --symbol "shop.defaults:values"'
    )
    reasons = {file["path"]: file["reason"] for file in summary["undecided_files"]}
    assert (reasons["rules.dat"], reasons["tools/a.py"]) == ("Unknown kind of file", "Code outside the folders to cover")
    # Coverage of the code asks for public functions, so only the private one is listed here.
    assert "src/shop/code.py" not in commands
    assert commands["src/shop/_hidden.py"].endswith('--symbol "shop._hidden.f"')


def test_a_linked_function_or_web_file_is_an_answer(shop):
    write(shop.project_root, {"src/shop/code.py": "def f(): ...\n", "src/shop/a.js": "function f() {}\n"})
    configure(shop, required_coverage_extensions=[".py", ".js"])
    assert answers(shop)["src/shop/a.js"] == "missing"
    shop.bindings.register_binding("S001", "src/shop/code.py", "f")
    shop.bindings.register_binding("S001", "src/shop/a.js", "src/shop/a.js")
    found = answers(shop)
    assert (found["src/shop/code.py"], found["src/shop/a.js"]) == ("linked", "linked")


def test_a_file_is_linked_part_by_part(shop):
    write(shop.project_root, {"src/shop/defaults.py": "LIMIT = 5\nSIZE = 2\n"})
    bind = shop.bindings.register_binding
    bind("S001", "src/shop/defaults.py", "shop.defaults.LIMIT")
    bind("S002", "pyproject.toml", "project.scripts")

    def missing():
        return [link["qualified_name"] for link in shop.behavior.summary()["missing_links"]]

    # The description of a package changes nothing, so it is never asked for.
    assert missing() == ["project.name", "tool", "shop.defaults.SIZE"]
    bind("S002", "pyproject.toml", "project.name")
    bind("S003", "pyproject.toml", "tool.shop.limit")
    shop.exclusions.add_rule(
        kind=ExclusionKind.symbol_pattern, pattern="shop.defaults.SIZE", reason="Only a hint", bypass_approval=True
    )
    assert missing() == []
    assert answers(shop)["pyproject.toml"] == "linked"


def test_the_check_only_fails_where_it_is_on(shop):
    write(shop.project_root, {"rules.dat": "x"})

    def codes():
        return {d["code"] for d in shop.compiler.inspect()["diagnostics"]}

    assert not codes() & {"E501", "E510"}
    assert shop.coverage_report()["behavior"]["required"] is False
    configure(shop, require_behavior_coverage=True)
    assert codes() >= {"E501", "E510"}
    assert not shop.coverage_report()["overall_ok"]
    assert any(s["qualified_name"] == "shop.defaults:values" for s in shop.suggest_bindings())
    link_all(shop)
    shop.exclusions.add_rule(
        kind=ExclusionKind.path_glob, pattern="rules.dat", reason="Sample data", bypass_approval=True
    )
    assert not codes() & {"E501", "E510"}
    preview = shop.preview_exclusions()
    assert [f["reason"] for f in preview["excluded_files"] if f["path"] == "rules.dat"] == ["Sample data"]


def test_a_module_is_linked_with_its_values(shop):
    records = shop.bind_module("S001", "src/shop/defaults.py")
    assert [record.qualified_name for record in records] == ["shop.defaults:values"]


@pytest.mark.parametrize("with_git", [True, False])
def test_files_are_listed_with_and_without_git(tmp_path, monkeypatch, with_git):
    write(tmp_path, {"a.txt": "", "b c è.txt": "", "node_modules/x.js": "", ".spec/config.json": "", "deep/d.txt": ""})
    if with_git:
        write(tmp_path, {".gitignore": "node_modules/\n"})
        subprocess.run([shutil.which("git"), "init", "-q"], cwd=tmp_path, check=True)
    else:
        monkeypatch.setattr(project_files.shutil, "which", lambda name: None)
    assert [name for name in list_project_files(tmp_path) if name != ".gitignore"] == ["a.txt", "b c è.txt", "deep/d.txt"]


# --- What the other checks see -------------------------------------------------------------------


@pytest.mark.parametrize("name, old, new, changed", [
    ("src/shop/defaults.py", "5", "500", ["S001"]),
    ("pyproject.toml", "shop.app:main", "shop.app:other", ["S002"]),
    ("pyproject.toml", "limit = 5", "limit = 500", ["S003"]),
    ("pyproject.toml", "# Settings", "# The settings", []),
])
def test_a_changed_value_names_its_specifications(shop, name, old, new, changed):
    write(shop.project_root, {"tests/test_ok.py": "def test_ok(): pass\n"})
    link_all(shop)
    assert shop.compiler.run().ok and shop.status()["is_verified"]
    target = shop.project_root / name
    token = shop.repo.compute_state_token()
    write(shop.project_root, {name: target.read_text(encoding="utf-8").replace(old, new)})
    assert shop.repo.compute_state_token() != token
    assert not shop.status()["is_verified"]
    warned = [d for d in shop.compiler.inspect()["diagnostics"] if d["code"] == "W202"]
    assert sorted(ref for d in warned for ref in d["entity_refs"] if ref.startswith("S")) == changed


def test_only_the_same_section_makes_two_specifications_close(shop):
    assert place_of("src\\a.py", "a.f") == "src/a.py"
    assert (place_of("a.toml", "a.toml"), place_of("a.toml", "tool.x")) == ("a.toml", "a.toml#tool.x")
    assert share_place("a.toml", "a.toml#tool") and share_place("a.toml#tool.x", "a.toml#tool")
    assert not share_place("a.toml#tool", "a.toml#tools") and not share_place("a.toml#tool.x", "a.toml#tool.y")
    shop.bindings.register_binding("S001", "pyproject.toml", "tool")
    shop.bindings.register_binding("S002", "pyproject.toml", "tool.shop.limit")
    shop.bindings.register_binding("S003", "pyproject.toml", "project.scripts")
    near = shop.neighbors._sharing_code(shop.neighbors.candidate(shop.get_node("S002")))
    assert near.keys() == {"S001", "S002"} and near["S001"] == "bound to the same section, pyproject.toml#tool"


def test_the_command_line_links_a_section_and_shows_what_is_left(shop, monkeypatch):
    monkeypatch.chdir(shop.project_root)
    runner = CliRunner()

    def run(*args):
        result = runner.invoke(app, list(args))
        return result.exit_code, json.loads(result.stdout)

    code, answer = run("bind", "S003", "--path", "pyproject.toml", "--symbol", "tool.shop")
    assert code == 0 and answer["data"]["kind"] == "section"
    code, shown = run("bindings", "get", answer["data"]["id"], "--preview")
    assert code == 0 and "limit = 5" in shown["data"]["source_preview"]["content"]
    assert run("bind", "S001", "--path", ".env", "--symbol", ".env")[0] != 0
    assert run("coverage")[1]["data"]["behavior"]["missing"] == 2


def _press(user, name):
    """Click the button that is on the page now, because a live update can replace the earlier one."""
    buttons = [e for e in user.client.elements.values() if isinstance(e, ui.button)]
    found = [b for b in buttons if name in (b.text, b.props.get("aria-label"))]
    UserInteraction(user, {found[0]}, None).click()


def test_the_bindings_page_shows_what_is_left_and_filters_by_kind(shop):
    link_all(shop)
    write(shop.project_root, {f"src/shop/v{n}.py": "A = 1\n" for n in range(9)} | {"rules.dat": "x"})

    async def scenario():
        async with user_simulation() as user:
            configure_context(shop.project_root)
            register_all_pages(force=True)
            await user.open("/bindings")
            await user.should_see("2 linked · 9 without a specification · 1 undecided")
            await user.should_see("Can it change behavior? Unknown kind of file.")
            await user.should_not_see("No specification for shop.v8:values")
            _press(user, "Copy the command for rules.dat")
            await user.should_see("Command copied")
            with user.client:
                (section,) = user.find(ui.expansion).elements
                assert "the check is off" in section.props["caption"]
                section.set_value(True)
                section.set_value(False)
            _press(user, "Next")
            await user.should_see("No specification for shop.v8:values")
            with user.client:
                (kinds,) = [s for s in user.find(ui.select).elements if "All kinds" in s.options.values()]
                kinds.set_value("values")
            await user.should_see("shop.defaults:values")
            await user.should_not_see("tool.shop")

    asyncio.run(scenario())


def test_the_bindings_page_says_when_nothing_is_left(shop):
    link_all(shop)
    configure(shop, require_behavior_coverage=True)

    async def scenario():
        async with user_simulation() as user:
            configure_context(shop.project_root)
            register_all_pages(force=True)
            await user.open("/bindings")
            await user.should_see("Every file has an answer.")
            with user.client:
                (section,) = user.find(ui.expansion).elements
            assert "spec run fails" in section.props["caption"]

    asyncio.run(scenario())
