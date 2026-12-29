"""S063: import of a SKILL.md or a .zip, inspected before anything is installed."""

import io
import stat
import struct
import zipfile

import pytest

from groundcontrol.services import skill_import
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.skill_import import read_skill_upload
from groundcontrol.services.skill_library import compose_skill

SKILL = compose_skill("charts", "Draw charts", "Use the script.").encode()


def archive(entries, compression=zipfile.ZIP_DEFLATED):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as zf:
        for name, data in entries:
            zf.writestr(name, data)
    return buffer.getvalue()


def raw_name(data, old, new):
    """Rename an entry in both headers, because zipfile normalizes the names it writes."""
    assert len(old) == len(new)
    return data.replace(old, new)


def test_markdown_file_is_previewed_without_writing(tmp_path):
    package = read_skill_upload("anything.md", b"\xef\xbb\xbf" + SKILL)
    assert (package.name, package.description, package.instructions) == ("charts", "Draw charts", "Use the script.")
    assert package.files == {"SKILL.md": SKILL}
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("prefix", ["", "some-folder/"])
def test_archive_is_installed_byte_by_byte(tmp_path, prefix):
    files = {
        "SKILL.md": SKILL,
        "scripts/draw.py": b"raise SystemExit('never run')\r\n",
        "references/guide.md": b"# Guide\r\n",
        "assets/logo.png": bytes(range(256)),
        "tool.SH": b"exit 1",
    }
    extra = [("__MACOSX/._SKILL.md", b"x"), (prefix + ".DS_Store", b"x"), (prefix + "scripts/", b"")]
    package = read_skill_upload("Charts (1).ZIP", archive([*((prefix + k, v) for k, v in files.items()), *extra]))
    assert package.files == files
    assert {row["path"] for row in package.listing() if row["executable"]} == {"scripts/draw.py", "tool.SH"}
    assert next(row for row in package.listing() if row["path"] == "assets/logo.png")["size"] == 256

    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Import", write_docs=False, write_skills=False)
    row = engine.skill_library.add("claude", package.files)
    folder = tmp_path / ".claude" / "skills" / "charts"
    assert row["folder"] == "charts"
    assert {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()} == files
    with pytest.raises(ValueError, match="already exists"):
        engine.skill_library.add("claude", {"SKILL.md": SKILL + b"new"})
    assert (folder / "SKILL.md").read_bytes() == SKILL


def _symlink():
    info = zipfile.ZipInfo("link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    return info


@pytest.mark.parametrize(
    ("entries", "reason"),
    [
        ([("readme.md", b"x")], "no SKILL.md"),
        ([("skill.md", SKILL)], "no SKILL.md"),
        ([("a/SKILL.md", SKILL), ("b/SKILL.md", SKILL)], "more than one"),
        ([("a/b/SKILL.md", SKILL)], "top folder"),
        ([("a/SKILL.md", SKILL), ("other.txt", b"x")], "top folder"),
        ([("SKILL.md", SKILL), ("../up.txt", b"x")], "Unsafe path"),
        ([("SKILL.md", SKILL), ("/abs.txt", b"x")], "Unsafe path"),
        ([("SKILL.md", SKILL), ("C:/x.txt", b"x")], "Unsafe path"),
        ([("SKILL.md", SKILL), ("a//b.txt", b"x")], "Unsafe path"),
        ([("SKILL.md", SKILL), ("nul.txt", b"x")], "Unsafe path"),
        ([("SKILL.md", SKILL), ("dot./x", b"x")], "Unsafe path"),
        ([("SKILL.md", SKILL), ("a.txt", b"x"), ("A.txt", b"y")], "same name"),
        ([("SKILL.md", SKILL), ("Docs/a", b"x"), ("docs/b", b"y")], "same name"),
        ([("SKILL.md", SKILL), ("a", b"x"), ("a/b", b"y")], "same name"),
        ([("SKILL.md", SKILL), (_symlink(), b"/etc/passwd")], "link"),
        ([("SKILL.md", b"no frontmatter")], "frontmatter"),
        ([("SKILL.md", b"\xff\xfe")], "UTF-8"),
        ([("SKILL.md", SKILL), *((f"f{i}", b"") for i in range(200))], "200 files"),
    ],
)
def test_unsafe_or_ambiguous_archives_are_rejected(entries, reason):
    with pytest.raises(ValueError, match=reason):
        read_skill_upload("x.zip", archive(entries))


def test_backslash_encryption_and_damage_are_rejected():
    plain = archive([("SKILL.md", SKILL), ("aa/b.txt", b"x")], zipfile.ZIP_STORED)
    with pytest.raises(ValueError, match="Unsafe path"):
        read_skill_upload("x.zip", raw_name(plain, b"aa/b.txt", b"aa\\b.txt"))
    encrypted = bytearray(plain)
    central = encrypted.index(b"PK\x01\x02")
    encrypted[central + 8] |= 1
    with pytest.raises(ValueError, match="encrypted"):
        read_skill_upload("x.zip", bytes(encrypted))
    with pytest.raises(ValueError, match="damaged"):
        read_skill_upload("x.zip", plain.replace(b"Use the script.", b"Use the scripT."))
    with pytest.raises(ValueError, match="damaged"):
        read_skill_upload("x.zip", b"not a zip")
    with pytest.raises(ValueError, match=".md or .zip"):
        read_skill_upload("x.tar", b"")


def test_size_limit_uses_extracted_bytes(monkeypatch):
    monkeypatch.setattr(skill_import, "MAX_BYTES", 1000)
    big = archive([("SKILL.md", SKILL), ("zeros", b"\0" * 5000)])
    assert len(big) < 1000
    with pytest.raises(ValueError, match="MB"):
        read_skill_upload("x.zip", big)
    # A false declared size never lets more data through.
    false = bytearray(big)
    entry = false.rindex(b"PK\x01\x02")
    false[entry + 24 : entry + 28] = struct.pack("<I", 10)
    with pytest.raises(ValueError, match="damaged"):
        read_skill_upload("x.zip", bytes(false))
    with pytest.raises(ValueError, match="MB"):
        read_skill_upload("x.md", SKILL + b"x" * 1000)
