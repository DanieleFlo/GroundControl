"""S063: the skill library reads, validates and changes installed skills."""

import os
import subprocess
import sys

import pytest

from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.skill_library import (
    compose_skill,
    description_problem,
    name_problem,
    skill_problems,
)
from groundcontrol.services.skills import BUNDLED_SKILL_NAMES, parse_skill_frontmatter

NOTES = {"name": "release-notes", "description": 'Write: "notes" # for a release.', "instructions": "# Steps\n\nRead the log."}
BUNDLED = "groundcontrol-todos"


@pytest.fixture
def engine(tmp_path):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Library", write_docs=False, write_skills=False)
    return eng


@pytest.fixture
def library(engine):
    return engine.skill_library


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def _write(root, target, folder, text):
    path = root / f".{target}" / "skills" / folder / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (">-\n  Read: this\n  and that", "Read: this and that"),
        ("|\n  First\n\n  Second", "First Second"),
        ("Plain text\n  continued", "Plain text continued"),
        ('"With \\"quotes\\" and\\nlines"', 'With "quotes" and lines'),
        ('"Broken \\q escape"', "Broken \\q escape"),
        ("'It''s fine'", "It's fine"),
        ("> not a block", "> not a block"),
    ],
)
def test_frontmatter_descriptions(value, expected):
    text = f"---\n# comment\n\nname: x\ndescription: {value}\nmetadata:\n  name: nested\nno separator\n---\nBody\n"
    meta = parse_skill_frontmatter(text)
    assert (meta["name"], meta["description"]) == ("x", expected)


def test_name_and_description_rules():
    for name in ("a", "a-1", "x" * 64):
        assert name_problem(name) is None
    for name in ("", "A", "a--b", "-a", "a-", "a_b", "è", "x" * 65, "../a", "a\n"):
        assert "lowercase" in name_problem(name)
    assert "Windows" in name_problem("con")
    assert description_problem("d" * 1024) is None
    assert "Enter" in description_problem("  ")
    assert "1024" in description_problem("d" * 1025)


def test_skill_problems_name_each_defect():
    assert skill_problems(compose_skill(**NOTES), "release-notes") == []
    assert "frontmatter" in skill_problems("# No frontmatter", "x")[0]
    assert "frontmatter" in skill_problems("---\nname: x\n", "x")[0]
    problems = skill_problems("---\nname: other\n---\n\n", "x")
    assert len(problems) == 3
    assert any("folder" in p for p in problems) and any("instructions" in p for p in problems)


def test_create_list_and_show(engine, library):
    snapshot, token = engine.repo.compute_snapshot(), engine.state_token()
    created = library.create("agents", **NOTES)
    assert engine.repo.compute_snapshot() == snapshot and engine.state_token() != token
    assert created["path"] == ".agents/skills/release-notes/SKILL.md"
    assert created["description"] == NOTES["description"]
    assert created["instructions"] == NOTES["instructions"]
    assert (created["origin"], created["problems"], created["linked"]) == ("custom", [], False)
    assert [f["path"] for f in created["files"]] == ["SKILL.md"]
    assert [row["folder"] for row in library.list_skills()] == ["release-notes"]
    assert not [p for p in (engine.project_root / ".agents").iterdir() if p.name != "skills"]

    before = _tree(engine.project_root / ".agents")
    with pytest.raises(ValueError, match="already exists"):
        library.create("agents", **{**NOTES, "description": "Other"})
    for invalid in ({"name": "Bad Name"}, {"name": "../up"}, {"description": ""}, {"instructions": " "}):
        with pytest.raises(ValueError):
            library.create("agents", **{**NOTES, **invalid})
    with pytest.raises(ValueError, match="destination"):
        library.create("all", **NOTES)
    assert _tree(engine.project_root / ".agents") == before
    for key in (("agents", "missing"), ("agents", ".."), ("nowhere", "release-notes")):
        with pytest.raises(ValueError):
            library.show(*key)


def test_edit_keeps_unknown_fields_and_other_files(engine, library):
    root = engine.project_root
    path = _write(root, "agents", "notes", "---\nname: notes\ndescription: Old\nlicense: MIT\n---\n\nBody\n")
    (path.parent / "scripts").mkdir()
    (path.parent / "scripts" / "run.py").write_bytes(b"print(1)\r\n")
    seen = library.show("agents", "notes")
    assert [f["path"] for f in seen["files"]] == ["SKILL.md", "scripts/run.py"]
    text = seen["source"].replace("Old", "New")
    snapshot, token = engine.repo.compute_snapshot(), engine.state_token()
    edited = library.edit("agents", "notes", seen["digest"], text.replace("\n", "\r\n"))
    assert engine.repo.compute_snapshot() == snapshot and engine.state_token() != token
    assert edited["description"] == "New" and path.read_bytes() == text.encode()
    assert (path.parent / "scripts" / "run.py").read_bytes() == b"print(1)\r\n"

    with pytest.raises(ValueError, match="changed on disk"):
        library.edit("agents", "notes", seen["digest"], text)
    with pytest.raises(ValueError, match="folder"):
        library.edit("agents", "notes", edited["digest"], text.replace("name: notes", "name: renamed"))
    # A changed supporting file also makes the version outdated.
    (path.parent / "scripts" / "run.py").write_bytes(b"print(2)\n")
    with pytest.raises(ValueError, match="changed on disk"):
        library.delete("agents", "notes", edited["digest"])
    assert path.read_bytes() == text.encode()


def test_invalid_skills_stay_visible_and_can_be_corrected(engine, library):
    path = _write(engine.project_root, "claude", "draft", "Just text")
    (engine.project_root / ".claude" / "skills" / "empty").mkdir()
    path.write_bytes(b"\xff\xfe broken")
    row = library.list_skills()[0]
    assert row["folder"] == row["name"] == "draft" and row["problems"]
    fixed = compose_skill("draft", "A draft", "Do it")
    assert library.edit("claude", "draft", library.show("claude", "draft")["digest"], fixed)["problems"] == []


def test_delete_removes_one_copy_only(engine, library):
    for target in ("agents", "claude"):
        library.create(target, **NOTES)
    folder = engine.project_root / ".agents" / "skills" / "release-notes"
    (folder / "locked.txt").write_text("x")
    os.chmod(folder / "locked.txt", 0o444)
    snapshot, token = engine.repo.compute_snapshot(), engine.state_token()
    library.delete("agents", "release-notes", library.show("agents", "release-notes")["digest"])
    assert engine.repo.compute_snapshot() == snapshot and engine.state_token() != token
    assert not folder.exists()
    assert [row["target"] for row in library.list_skills()] == ["claude"]
    assert [p.name for p in (engine.project_root / ".agents").iterdir()] == ["skills"]


def test_bundled_skills_install_and_restore(engine, library):
    root = engine.project_root
    assert [s["name"] for s in library.missing_bundled()] == list(BUNDLED_SKILL_NAMES)
    row = library.install_bundled("agents", BUNDLED)
    assert row["origin"] == "bundled"
    assert BUNDLED not in [s["name"] for s in library.missing_bundled()]
    with pytest.raises(ValueError, match="already exists"):
        library.install_bundled("agents", BUNDLED)
    with pytest.raises(ValueError, match="bundled"):
        library.install_bundled("agents", "unknown")
    with pytest.raises(ValueError, match="modified"):
        library.restore("agents", BUNDLED, row["digest"])

    path = root / row["path"]
    original = path.read_bytes()
    # A checkout with Windows line endings is not a modification.
    path.write_bytes(original.replace(b"\n", b"\r\n"))
    assert library.show("agents", BUNDLED)["origin"] == "bundled"
    path.write_bytes(original + b"\nExtra\n")
    (path.parent / "extra.md").write_text("mine")
    changed = library.show("agents", BUNDLED)
    assert changed["origin"] == "modified"
    with pytest.raises(ValueError, match="changed on disk"):
        library.restore("agents", BUNDLED, "old")
    assert library.restore("agents", BUNDLED, changed["digest"])["origin"] == "bundled"
    assert path.read_bytes() == original and (path.parent / "extra.md").read_text() == "mine"

    custom = _write(root, "claude", BUNDLED, compose_skill(BUNDLED, "Mine", "My own steps"))
    text = custom.read_bytes()
    seen = library.show("claude", BUNDLED)
    assert seen["origin"] == "custom"
    with pytest.raises(ValueError, match="modified"):
        library.restore("claude", BUNDLED, seen["digest"])
    assert custom.read_bytes() == text


def _link(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def test_links_are_readable_but_never_written(engine, library, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    source = outside / "shared"
    source.mkdir()
    (source / "SKILL.md").write_text(compose_skill("shared", "Shared", "Steps"), encoding="utf-8", newline="\n")
    _link(engine.project_root / ".agents" / "skills" / "shared", source)
    _link(engine.project_root / ".claude" / "skills", outside)
    before = _tree(outside)
    assert len(engine.list_skills(target="all")["installed"]) == 2
    for target in ("agents", "claude"):
        row = library.show(target, "shared")
        assert row["linked"] is True
        with pytest.raises(ValueError, match="link"):
            library.delete(target, "shared", row["digest"])
        with pytest.raises(ValueError, match="link"):
            library.edit(target, "shared", row["digest"], row["source"])
    with pytest.raises(ValueError, match="link"):
        library.create("claude", **NOTES)
    assert _tree(outside) == before


def test_failed_write_leaves_nothing_behind(engine, library, monkeypatch):
    def fail(*_args):
        raise PermissionError("locked")

    monkeypatch.setattr(os, "rename", fail)
    with pytest.raises(PermissionError):
        library.create("agents", **NOTES)
    assert _tree(engine.project_root / ".agents") == {}
    assert [p.name for p in (engine.project_root / ".agents").iterdir()] == ["skills"]


def test_agents_md_skill_table(engine, library):
    assert engine.wiki.agents_skills_outdated() is False
    engine.wiki.compile_agents_md()
    assert engine.wiki.agents_skills_outdated() is False
    path = _write(engine.project_root, "agents", "folded", "---\nname: folded\ndescription: >-\n  One\n  two\n---\nBody\n")
    assert engine.wiki.agents_skills_outdated() is True
    engine.wiki.compile_agents_md()
    agents = engine.project_root / "AGENTS.md"
    assert "| `folded` | `.agents/skills/folded/SKILL.md` | One two |" in agents.read_text(encoding="utf-8")
    agents.write_bytes(agents.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert engine.wiki.agents_skills_outdated() is False
    path.unlink()
    config = engine.get_config()
    config.manage_agents_md = False
    engine.repo.save_config(config)
    assert engine.wiki.agents_skills_outdated() is False
