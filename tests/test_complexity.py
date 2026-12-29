"""S067: folder statistics, the Code Complexity page and the editable limit."""

import asyncio
import math

import pytest
from nicegui import ui
from nicegui.testing import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.actions import READ_ONLY_HINT
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.audits import ChangeEntry, ChangeItem
from groundcontrol.services.complexity import limit_problem
from groundcontrol.services.engine import GroundControlEngine

SIZES = {"src/app/core/big.py": 400, "src/app/core/small.py": 20, "src/app/ui/page.py": 100, "src/app/main.py": 60}
_STATISTICS = ("mean", "deviation", "median", "minimum", "maximum")


def _add(engine, path, text):
    file = engine.project_root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


@pytest.fixture
def engine(tmp_path):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Complexity", write_docs=False, write_skills=False)
    for path, lines in SIZES.items():
        _add(eng, path, "x = 1\n" * lines)
    config = eng.get_config()
    config.required_coverage_paths = ["src"]
    eng.repo.save_config(config)
    return eng


def _browse(engine, scenario, *, read_only=False):
    async def run():
        async with user_simulation() as user:
            configure_context(engine.project_root, read_only=read_only)
            dash_app.register_all_pages(force=True)
            await user.open("/complexity")
            await user.should_see("Folder or file" if engine.complexity_report()["files"] else "No source", retries=50)
            await scenario(user)

    asyncio.run(run())


def _of_class(user, name):
    return [e for e in user.client.elements.values() if name in e.classes]


def _texts(element):
    return [e.text for e in element.descendants() if isinstance(e, ui.label)]


def _rows(user):
    """Name of each folder and file row, in display order."""
    names = [_texts(e)[0] for e in user.client.layout.descendants() if "gc-cx-name" in e.classes]
    return names


def _set(user, kind, value):
    with user.client:
        next(e for e in user.client.elements.values() if isinstance(e, kind)).set_value(value)


def _toggle(user, name, is_open):
    for folder in _of_class(user, "gc-cx-folder"):
        if _texts(folder)[0] == name:
            listener = next(item for item in folder._event_listeners.values() if item.type == "toggle")
            folder._handle_event({"listener_id": listener.id, "args": is_open})
            return
    raise AssertionError(name)


# --- Statistics ---


def test_statistics_cover_every_file_at_any_depth(engine):
    folders = engine.complexity_report()["folders"]
    scores = {path: (3 * lines + 10) / 60 for path, lines in SIZES.items()}
    assert set(folders) == {".", "src", "src/app", "src/app/core", "src/app/ui"}
    for folder, row in folders.items():
        inside = [score for path, score in scores.items() if folder == "." or path.startswith(folder + "/")]
        mean, middle = sum(inside) / len(inside), sorted(inside)
        deviation = math.sqrt(sum((score - mean) ** 2 for score in inside) / len(inside))
        median = (middle[(len(middle) - 1) // 2] + middle[len(middle) // 2]) / 2
        expected = (mean, deviation, median, min(inside), max(inside))
        assert [row[key] for key in _STATISTICS] == pytest.approx(expected, abs=0.0051), folder
        assert (row["measured"], row["unmeasured"], row["exceeded"]) == (len(inside), 0, 0)


def test_a_folder_without_measured_files_has_no_statistics(engine):
    _add(engine, "src/native/a.c", "int a;")
    _add(engine, "src/native/b.py", "def broken(")
    folders = engine.complexity_report()["folders"]
    assert (folders["src/native"]["measured"], folders["src/native"]["unmeasured"]) == (0, 2)
    assert {folders["src/native"][key] for key in _STATISTICS} == {None}
    assert (folders["."]["measured"], folders["."]["unmeasured"]) == (4, 2)


# --- Limit ---


@pytest.mark.parametrize("value", [None, 0, -3, 1.5, float("inf"), float("nan")])
def test_an_invalid_limit_saves_nothing(engine, value):
    config = engine.repo.spec_dir / "config.json"
    before = config.read_bytes()
    with pytest.raises(ValueError, match="whole number of at least 1"):
        engine.set_complexity_limit(value)
    assert limit_problem(value) and config.read_bytes() == before


def test_a_new_limit_marks_files_and_needs_a_new_run_but_keeps_audit_points(engine):
    engine.audits.create({"title": "Hunt", "prompt": "Look", "workflow_ids": ["bugfix"], "every_points": 60})
    with engine.audits.store.session(write=True) as db:
        item = ChangeItem(kind="file", id="a.py", points=194)
        engine.audits.store.add_change(db, ChangeEntry(run_id="R1", at=engine.audits.clock(), items=[item]))
    points, snapshot = engine.audits.show("AUD-0001")["points"], engine.repo.compute_snapshot()
    before = engine.get_config().model_dump()
    assert engine.set_complexity_limit(20.0) == 20
    assert engine.get_config().model_dump() == {**before, "complexity_limit": 20}
    report = engine.complexity_report()
    assert (report["limit"], report["exceeded"]) == (20, 1)
    assert [report["folders"][key]["exceeded"] for key in ("src/app/core", "src/app/ui")] == [1, 0]
    assert engine.repo.compute_snapshot() != snapshot
    assert engine.audits.show("AUD-0001")["points"] == points != 0


# --- Page ---


def test_closed_folders_show_statistics_and_open_on_demand(engine):
    async def scenario(user):
        # `src` contains only `app`, so both share one row, open from the start.
        assert _rows(user) == ["src/app", "core", "ui", "main.py"]
        core = next(e for e in _of_class(user, "gc-cx-folder") if _texts(e)[0] == "core")
        assert _texts(core)[1:] == [
            "Files", "2", "Mean", "10.67", "Std dev", "9.50", "Median", "10.67", "Min", "1.17", "Max", "20.17",
        ]
        _toggle(user, "core", True)
        assert _rows(user) == ["src/app", "core", "big.py", "small.py", "ui", "main.py"]
        await user.should_see("400 statements · 1 cyclomatic · 0 specs")
        await user.should_see("20.17 / 85")
        # Closing and opening again neither repeats the files nor forgets the choice.
        _toggle(user, "core", False)
        _toggle(user, "core", True)
        _set(user, ui.select, "name")
        assert _rows(user) == ["src/app", "core", "big.py", "small.py", "ui", "main.py"]
        user.find("Collapse all").click()
        await user.should_not_see("main.py")
        assert _rows(user) == ["src/app"]
        user.find("Expand all").click()
        await user.should_see("page.py")
        assert len(_rows(user)) == 7

    _browse(engine, scenario)


def test_filters_open_folders_and_keep_their_statistics(engine):
    engine.set_complexity_limit(20)

    async def scenario(user):
        _set(user, ui.input, "CORE sma")
        assert _rows(user) == ["src/app", "core", "small.py"]
        core = next(e for e in _of_class(user, "gc-cx-folder") if _texts(e)[0] == "core")
        assert _texts(core)[2] == "2"
        _toggle(user, "core", True)
        _set(user, ui.input, "nothing")
        await user.should_see("No file matches the filter.")
        _set(user, ui.input, None)
        assert _rows(user) == ["src/app", "core", "ui", "main.py"]
        _set(user, ui.switch, True)
        assert _rows(user) == ["src/app", "core", "big.py"]
        await user.should_see("1 above limit")

    _browse(engine, scenario)


def test_several_roots_get_a_total_and_unmeasured_files_a_reason(engine):
    _add(engine, "tools/broken.py", "def broken(")
    config = engine.get_config()
    config.required_coverage_paths = ["src", "tools"]
    engine.repo.save_config(config)

    async def scenario(user):
        assert _rows(user) == ["All files", "src/app", "core", "ui", "main.py", "tools", "broken.py"]
        await user.should_see("1 not measured")
        await user.should_see("Cannot measure tools/broken.py")
        await user.should_see("–")

    _browse(engine, scenario)


def test_an_empty_project_says_so(tmp_path):
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Empty", write_docs=False, write_skills=False)

    async def scenario(user):
        await user.should_see("No source files to measure.")
        await user.should_see("0 files above the limit")

    _browse(engine, scenario)


def test_change_the_limit_after_seeing_its_effect(engine):
    async def scenario(user):
        _toggle(user, "core", True)
        user.find("Change limit").click()
        await user.should_see("0 files would be above this limit")
        _set(user, ui.number, 0)
        user.find("Save").click()
        await asyncio.sleep(0.1)
        await user.should_see("Enter a whole number of at least 1")
        assert engine.get_config().complexity_limit == 85
        _set(user, ui.number, 5)
        await user.should_see("2 files would be above this limit")
        assert engine.get_config().complexity_limit == 85
        user.find("Save").click()
        await user.should_see("Complexity limit is now 5. Run spec run to verify again.", retries=50)
        await user.should_see("2 files above the limit", retries=50)
        await user.should_not_see("Change the complexity limit")
        # The scale now ends at the highest score, so the limit gets its own mark.
        assert _of_class(user, "gc-cx-limit-mark")
        assert "small.py" in _rows(user)
        assert engine.get_config().complexity_limit == 5

    _browse(engine, scenario)


def test_a_change_elsewhere_refreshes_the_page(engine):
    async def scenario(user):
        engine.set_complexity_limit(20)
        with user.client:
            for timer in list(user.find(ui.timer).elements):
                timer.callback()
        await user.should_see("1 file above the limit", retries=50)

    _browse(engine, scenario)


def test_read_only_shows_the_limit_and_disables_its_change(engine):
    async def scenario(user):
        await user.should_see("85")
        button = next(b for b in user.find(ui.button).elements if b.text == "Change limit")
        assert not button.enabled
        await user.should_see(READ_ONLY_HINT)

    _browse(engine, scenario, read_only=True)
