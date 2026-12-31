"""The C functions give the same answers as Python, and nothing breaks without them (S081)."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.native import library
from groundcontrol.services import native_build
from groundcontrol.storage import file_state, project_files

HAS_COMPILER = any(native_build._compilers())
needs_compiler = pytest.mark.skipif(
    not HAS_COMPILER or sys.platform != "win32", reason="These functions need Windows and a C compiler"
)


@pytest.fixture(autouse=True)
def own_library(tmp_path_factory, monkeypatch):
    """Keep the library of the user out of the tests."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.mktemp("cache")))
    monkeypatch.setattr(library, "_SHIPPED", tmp_path_factory.mktemp("package"))
    monkeypatch.delenv(library.SWITCH, raising=False)
    library.forget()
    yield
    library.forget()


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "tree"
    for name in ("a.json", "B.JSON", "note.md", "è 文.json", "sub/c.json", "sub/deep/d.json",
                 ".hidden/e.json", "sub/__pycache__/f.json", "empty.json"):
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("" if name == "empty.json" else name, encoding="utf-8")
    (root / "bare").mkdir()
    return root


def _python_count(folder, pattern, *, deep, hidden):
    text = "".join(
        file_state._folder_state(base, pattern)
        for base, folders, _ in os.walk(folder)
        if (deep or base == str(folder))
        and "__pycache__" not in base
        and (hidden or ".hidden" not in base)
    )
    return text.count(";")


@needs_compiler
def test_c_sees_the_same_files_as_python(tree):
    native_build.build_native_library()
    for ending in ("", ".json", ".md", ".none"):
        for deep in (True, False):
            for hidden in (True, False):
                answer = library.scan(tree, ending, deep=deep, hidden=hidden)
                assert int(answer.rsplit(":", 1)[1]) == _python_count(tree, "*" + ending, deep=deep, hidden=hidden)
    assert library.scan(tree / "missing", "", deep=True, hidden=True).endswith("|0:0:0")


@needs_compiler
@pytest.mark.parametrize("native", [True, False])
def test_every_change_gives_another_state(tree, monkeypatch, native):
    if native:
        native_build.build_native_library()
    assert (library.load() is not None) is native
    seen = []

    def state():
        return file_state.tree_state(tree, "*.json"), file_state.folder_state(tree, "*.json")

    def changed(change, *, top=False):
        before = state()
        assert before == state()
        change()
        after = state()
        assert before[0] != after[0] and (before[1] != after[1]) is top
        seen.append(after[0])

    file = tree / "sub" / "c.json"
    changed(lambda: os.utime(file, ns=(10**18, 10**18)))
    changed(lambda: (file.write_text("longer than before"), os.utime(file, ns=(10**18, 10**18))))
    changed(lambda: file.rename(tree / "sub" / "g.json"))
    changed(lambda: (tree / "sub" / "g.json").rename(tree / "g.json"), top=True)
    changed(lambda: (tree / "g.json").unlink(), top=True)
    changed(lambda: (tree / "sub" / "new.json").write_text("new"))
    changed(lambda: (tree / "sub").rename(tree / "other"))
    assert len(set(seen)) == len(seen)
    # Two files that exchange their content and dates are not the same as before.
    one, two = tree / "a.json", tree / "B.JSON"
    for file, text, date in ((one, "1", 10**18), (two, "22", 2 * 10**18)):
        file.write_text(text)
        os.utime(file, ns=(date, date))

    def exchange():
        one.rename(tree / "x")
        two.rename(one)
        (tree / "x").rename(two)

    changed(exchange, top=True)


@needs_compiler
def test_python_reads_a_tree_that_c_refuses(tree):
    native_build.build_native_library()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tree / "link"), str(tree / "sub")], check=True, capture_output=True)
    assert library.scan(tree, ".json", deep=True, hidden=True) is None
    assert "a.json:" in file_state.tree_state(tree, "*.json")
    assert library.scan("x" * library._LONGEST_PATH, "", deep=True, hidden=True) is None


@needs_compiler
def test_the_library_is_used_only_when_it_fits(monkeypatch, tmp_path):
    assert library.load() is None
    first = native_build.build_native_library()
    assert native_build.build_native_library() == first and library.load() is not None
    monkeypatch.setenv(library.SWITCH, "0")
    library.forget()
    assert library.load() is None
    monkeypatch.delenv(library.SWITCH)
    sources = tmp_path / "sources"
    shutil.copytree(library._FOLDER, sources, ignore=shutil.ignore_patterns("built", "__pycache__"))
    monkeypatch.setattr(library, "_FOLDER", sources)
    text = (sources / "scan.c").read_bytes().replace(b"\r\n", b"\n")
    (sources / "scan.c").write_bytes(text.replace(b"\n", b"\r\n"))
    library.forget()
    assert library.load() is not None
    (sources / "scan.c").write_bytes(text + b"\n")
    library.forget()
    assert library.load() is None
    library.library_file().write_bytes(b"not a library")
    library.forget()
    assert library.load() is None


@pytest.mark.skipif(sys.platform != "win32", reason="Only Windows answers slowly")
def test_windows_is_not_asked_for_the_processor(monkeypatch):
    name = library.library_file().name
    monkeypatch.setattr(library.platform, "machine", lambda: pytest.fail("This asks a system service"))
    assert library.library_file().name == name
    monkeypatch.undo()
    assert name == library.library_name(sys.platform, library.platform.machine())


def test_the_command_says_why_nothing_was_built(monkeypatch, tmp_path):
    def build():
        result = CliRunner().invoke(app, ["native", "build"])
        assert result.exit_code == 1
        return json.loads(result.stdout)["data"]["message"]

    monkeypatch.setenv("ELAN_HOME", str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda name: None)
    for system in ("win32", "linux"):
        monkeypatch.setattr(sys, "platform", system)
        assert "No C compiler was found" in build()
    monkeypatch.setattr(shutil, "which", lambda name: sys.executable)
    assert "unknown option" in build().lower()
    assert json.loads(CliRunner().invoke(app, ["native", "status"]).stdout)["data"]["in_use"] is False


@pytest.mark.parametrize("has_tools", [True, False])
def test_a_mac_without_developer_tools_is_not_asked_to_install_them(monkeypatch, has_tools):
    """There, the command `clang` exists and only opens a window that offers the tools."""
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(shutil, "which", lambda name: name)
    monkeypatch.setattr(
        native_build.subprocess, "run", lambda command, **options: SimpleNamespace(returncode=0 if has_tools else 2)
    )
    assert [str(compiler) for compiler, _ in native_build._compilers()] == ["clang", "gcc"] * has_tools


@needs_compiler
def test_a_library_of_the_package_needs_no_compiler():
    old = library.shipped_file().with_name("old" + library.shipped_file().suffix)
    old.touch()
    result = CliRunner().invoke(app, ["native", "build", "--package"])
    assert json.loads(result.stdout)["data"]["library"] == str(library.shipped_file())
    assert not old.exists() and not library.library_file().exists()
    status = json.loads(CliRunner().invoke(app, ["native", "status"]).stdout)["data"]
    assert status == {"in_use": True, "library": str(library.shipped_file())}
    # One that this computer cannot open is ignored, and the one compiled here comes first.
    native_build.build_native_library()
    assert Path(library.load()._name) == library.library_file()
    library.shipped_file().with_name("broken").write_bytes(b"not a library")
    assert library._open(library.shipped_file().with_name("broken")) is None


def test_the_package_has_the_libraries_of_the_present_sources():
    """After a change of the C code: `spec native build --package` on Windows and on Linux."""
    folder = Path(library.__file__).parent / "built"
    computers = (("win32", "AMD64"), ("linux", "x86_64"))
    assert {file.name for file in folder.iterdir()} == {library.library_name(*one) for one in computers}


@needs_compiler
def test_the_command_builds_the_library():
    result = json.loads(CliRunner().invoke(app, ["native", "build"]).stdout)["data"]
    assert Path(result["library"]).is_file()
    assert json.loads(CliRunner().invoke(app, ["native", "status"]).stdout)["data"]["in_use"] is True


def test_project_files_stay_inside_the_project(tmp_path, monkeypatch):
    root, outside = tmp_path / "project", tmp_path / "outside"
    for file in (root / "src" / "a.py", root / "b.md", root / ".spec" / "c.json", outside / "d.py"):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("x", encoding="utf-8")
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(root / "link"), str(outside)], check=True, capture_output=True)
    else:
        (root / "link").symlink_to(outside)
        (root / "one.py").symlink_to(outside / "d.py")
        (root / "two.py").symlink_to(root / "src" / "a.py")
    names = ["src/a.py", "b.md", ".spec/c.json", "link/d.py", "gone.py", "src"]
    expected = ["b.md", "src/a.py"]
    if sys.platform != "win32":
        names += ["one.py", "two.py"]
        expected += ["two.py"]
    monkeypatch.setattr(project_files, "_git_files", lambda root: names)
    assert project_files.list_project_files(root) == expected


@needs_compiler
def test_thm_native_scan_ignores_order_and_is_optional(tmp_path, monkeypatch):
    """The C digest is a sum of one hash for each file, as in the Lean model, and Python answers without it."""
    native_build.build_native_library()

    def digest(*names):
        folder = tmp_path / "files"
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
        for name in names:
            (folder / name).write_text(name)
            os.utime(folder / name, ns=(10**18, 10**18))
        answer = library.scan(folder, "", deep=True, hidden=True).rsplit("|", 1)[1]
        return [int(part, 16) for part in answer.split(":")[:2]]

    alone = [digest(name) for name in ("a", "b", "c")]
    assert digest("a", "b", "c") == digest("c", "a", "b")
    assert digest("a", "b", "c") == [sum(column) % 2**64 for column in zip(*alone, strict=True)]
    monkeypatch.setenv(library.SWITCH, "0")
    library.forget()
    assert library.scan(tmp_path, "", deep=True, hidden=True) is None


@needs_compiler
def test_c_resolves_paths_as_python(tree, monkeypatch):
    native_build.build_native_library()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tree / "link"), str(tree / "sub")], check=True, capture_output=True)
    long = tree / ("x" * 120) / ("y" * 120)
    os.makedirs(f"\\\\?\\{long}")
    dotted = tree / "dotted."
    os.mkdir(f"\\\\?\\{dotted}")
    monkeypatch.chdir(tree)
    paths = [
        tree, tree / "a.json", tree / "A.JSON", tree / "b.json", tree / "è 文.json", tree / "sub" / ".." / "a.json",
        tree / "link" / "c.json", tree / "link" / ".." / "a.json", tree / "missing" / "file", tree / "a.json" / "x",
        long, dotted, Path("a.json"), Path("."), Path("C:/"), Path("NUL"), Path("//localhost/none/x"),
    ]
    assert [str(library.resolve(path)) for path in paths] == [str(path.resolve()) for path in paths]
    # A link that changes is followed again.
    (tree / "link").rmdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tree / "link"), str(tree / "bare")], check=True, capture_output=True)
    assert library.resolve(tree / "link") == tree / "bare"
