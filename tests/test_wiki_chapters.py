"""Chapters written by agents, generated indexes, chapter search, reading and the automatic log."""

from __future__ import annotations

import io
import json
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.cli.runtime import read_text_input
from groundcontrol.ir.models import NodeKind
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.wiki import WikiService
from groundcontrol.services.wiki_index import page_summary
from groundcontrol.services.wiki_reading import read_chapter, read_level
from groundcontrol.services.wiki_sections import (
    LONG_PAGE_TOKENS,
    add_chapter_list,
    chapter_slug,
    chapters,
    introduction,
    own_chapter_list,
    scan_sections,
    shift_headings,
)
from groundcontrol.storage.chapters import ChapterSearchIndex

runner = CliRunner()


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Chapters", write_agents_md=False, write_skills=False)
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Order totals", payload={"intent": "Add prices."})
    return eng


def _cli(engine: GroundControlEngine, *args: str, text: str | None = None) -> tuple[int, dict]:
    result = runner.invoke(app, ["-p", str(engine.project_root), *args], input=text)
    return result.exit_code, json.loads(result.stdout)["data"]


def _index(engine: GroundControlEngine) -> str:
    return engine.wiki.index_path().read_text(encoding="utf-8")


def _guide_lines(engine: GroundControlEngine, name: str) -> list[str]:
    return (engine.wiki.wiki_dir() / "guides" / f"{name}.md").read_text(encoding="utf-8").splitlines()


def _long(words: int = 250) -> str:
    return "Detail text. " * words


# --- Sections ---


def test_sections_ignore_headings_in_code_and_end_before_the_next_chapter():
    text = "\n".join(
        [
            "---", "# not: a heading", "---", "# Page", "", "Intro.", "",
            "## One", "", "```bash", "# comment", "~~~", "## also code", "```", "", "### Part", "", "x", "",
            "## Two", "", "Two text that is long enough.", "", "---", "Navigation: [Index](i.md)",
        ]
    )  # fmt: skip
    found = {s.title: (s.start, s.end) for s in scan_sections(text)}
    assert found == {"Page": (4, 22), "One": (8, 18), "Part": (16, 18), "Two": (20, 22)}
    assert [s.title for s in chapters(text, generated=False)] == ["One", "Two"]
    assert introduction(text) == "# Page\n\nIntro."


def test_section_ids_are_unique_and_chapters_keep_the_plain_one():
    text = "# A\n\n## B\n\n### Notes\n\n## Notes\n\n## Notes\n\n## Perché\n"
    assert [s.id for s in scan_sections(text)] == ["a", "b", "notes-3", "notes", "notes-2", "perché"]
    assert chapter_slug("!!!") == "chapter"


def test_gist_uses_the_subtitle_or_the_first_sentence_outside_code_and_tables():
    text = (
        "# P\n\n## A\n\n> The subtitle\n\nBody.\n\n## B\n\n```sh\nrun something long here\n```\n\n| a table row here |\n\n"
        f"- **See** [the guide](g.md) before `run` {'word ' * 30}\n\n## C\n\nshort\n"
    )
    gists = {s.title: s.gist for s in chapters(text, generated=False)}
    assert gists["A"] == "The subtitle"
    assert gists["B"].startswith("See the guide before run word") and gists["B"].endswith("…")
    assert gists["C"] == ""


def test_generated_pages_split_long_sections_and_leave_out_relations():
    text = (
        f"# P\n\n## Requirements\n\n### R1\n\n{_long()}\n\n### R2\n\nshort\n\n## Long\n\n{_long()}\n\n"
        "## Backlinks (Referenced By)\n\n- one\n"
    )
    assert [s.title for s in chapters(text, generated=True)] == ["R1", "R2", "Long"]
    assert [s.title for s in chapters(text, generated=False)][0] == "Requirements"
    assert chapters("# P\n\n## A\n\nshort\n", generated=True) == []


def test_long_pages_list_their_own_chapters_with_correct_lines():
    short = "# P\n\n## A\n\nshort\n"
    assert add_chapter_list(short, generated=False) == short
    assert own_chapter_list(short) == []
    text = add_chapter_list(f"# P\n\nIntro.\n\n## A\n\n{_long(400)}\n\n## B\n\nEnd text of chapter b.\n", generated=False)
    assert len(text) // 4 > LONG_PAGE_TOKENS
    assert own_chapter_list(text) == [f"- {section.entry()}" for section in chapters(text, generated=False)]
    assert introduction(text) == "# P\n\nIntro."


def test_shift_headings_keeps_code_and_the_deepest_level():
    assert shift_headings("# A\n```\n# code\n```\n###### F", 3) == "### A\n```\n# code\n```\n###### F"
    assert shift_headings("#### A", 3) == "#### A"
    assert shift_headings("text", 3) == "text"


def test_page_summary_prefers_the_frontmatter_and_falls_back_to_the_file_name():
    assert page_summary("---\nsummary: Short\n---\n\n# T\n\nText", "F") == ("T", "Short")
    assert page_summary("> quote\n\nFirst text\n\n# T\n\n# U", "F") == ("T", "First text")
    assert page_summary("", "F") == ("F", "")


# --- Chapters written by agents ---


def test_agents_write_chapters_and_the_system_composes_the_page(engine):
    engine.wiki.compile_wiki()
    code, data = _cli(
        engine, "wiki", "write", "order rules", "How totals work", "--subtitle", "Prices, taxes and rounding",
        "--about", "S001", "--page-summary", "Rules about orders.", text="# Totals\n\nPrices are added.\n",
    )  # fmt: skip
    assert (code, data["action"], data["chapter"]) == (0, "added", "how-totals-work")
    assert data["path"] == "docs/wiki/guides/order-rules.md"
    assert _cli(engine, "wiki", "write", "order-rules", "Discounts", text="Discounts come first.")[0] == 0

    lines = _guide_lines(engine, "order-rules")
    assert lines[5:15] == [
        "# Order rules", "", "Rules about orders.", "", "## How totals work", "",
        "> Prices, taxes and rounding", "", "### Totals", "",
    ]  # fmt: skip
    index = _index(engine)
    assert "- [Order rules](wiki/guides/order-rules.md)" in index
    first, second = chapters("\n".join(lines), generated=False)
    assert f"  - L{first.start}-{first.end} ~{first.tokens} tok How totals work — Prices, taxes and rounding" in index
    assert lines[second.start - 1] == "## Discounts"
    assert engine.wiki.lint_wiki(log_event=False)["ok"] is True

    # The same title replaces the chapter in place and keeps the page summary.
    assert _cli(engine, "wiki", "write", "order rules", "How totals work", text="New text.")[1]["action"] == "updated"
    lines = _guide_lines(engine, "order-rules")
    assert lines[7:12] == ["Rules about orders.", "", "## How totals work", "", "New text."]

    # Order, removal of a chapter and of the page with its last chapter.
    assert _cli(engine, "wiki", "move", "order-rules", "discounts", "--after", "")[0] == 0
    assert _cli(engine, "wiki", "write", "order-rules", "Taxes", "--after", "discounts", text="Taxes.")[0] == 0
    order = [chapter.id for chapter in engine.repo.get_guide("order-rules").chapters]
    assert order == ["discounts", "taxes", "how-totals-work"]
    for chapter in order:
        code, data = _cli(engine, "wiki", "remove", "order-rules", chapter)
        assert code == 0
    assert data["path"] is None
    assert engine.repo.list_guides() == []
    assert "order-rules" not in _index(engine)


def test_a_chapter_does_not_need_or_fake_a_full_compile(engine):
    engine.wiki.compile_wiki()
    engine.chapters.write("notes", "First", "Text.")
    assert engine.wiki.index.snapshot() == engine.repo.compute_snapshot()
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Later")
    engine.chapters.write("notes", "Second", "Text.")
    assert engine.wiki.index.snapshot() != engine.repo.compute_snapshot()
    assert engine.wiki.stale_pages_count() > 0
    engine.wiki.index_path().unlink()
    engine.chapters.write("notes", "Third", "Text.")
    assert engine.wiki.index.snapshot() == "none"


@pytest.mark.parametrize(
    ("args", "text", "message"),
    [
        (("p", "Title"), " \n", "Invalid body"),
        (("p", " "), "Text", "Invalid title"),
        (("p", "Two\nlines"), "Text", "Invalid title"),
        (("p", "Title", "--subtitle", "Two\nlines"), "Text", "Invalid subtitle"),
        (("p", "Title", "--page-summary", "Two\nlines"), "Text", "Invalid summary"),
        ((" ", "Title"), "Text", "Invalid page"),
        (("p", "Title", "--about", "S404"), "Text", "Unknown specification 'S404'"),
        (("p", "Title", "--after", "nothing"), "Text", "Unknown chapter 'nothing'"),
        (("p", "Title", "--after", "title"), "Text", "Unknown chapter 'title'"),
        (("p", "Title", "--file", "missing.md"), None, "Failed to read text"),
    ],
)
def test_invalid_chapters_are_refused_without_changes(engine, args, text, message):
    code, data = _cli(engine, "wiki", "write", *args, text=text)
    assert code == 2 and message in data["message"]
    assert engine.repo.list_guides() == []


def test_unknown_chapters_cannot_be_moved_or_removed(engine):
    assert _cli(engine, "wiki", "remove", "none", "x")[0] == 2
    engine.chapters.write("notes", "First", "Text.")
    assert _cli(engine, "wiki", "move", "notes", "x", "--after", "")[0] == 2


def test_a_failed_publication_restores_the_previous_chapters(engine, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("locked")

    engine.chapters.write("notes", "First", "Text.")
    monkeypatch.setattr(WikiService, "_publish_pages", fail)
    code, data = _cli(engine, "wiki", "write", "notes", "Second", text="More.")
    assert (code, data["error_code"]) == (1, "WIKI_WRITE_FAILED")
    assert _cli(engine, "wiki", "write", "other", "New", text="More.")[0] == 1
    assert [(g.id, [c.id for c in g.chapters]) for g in engine.repo.list_guides()] == [("notes", ["first"])]


def test_the_index_marks_chapters_whose_specification_changed(engine):
    engine.chapters.write("notes", "Totals", "Text.", about=["S001"])
    engine.wiki.compile_wiki()
    assert "[review:" not in _index(engine)
    engine.update_node("S001", {"title": "Order totals and taxes"})
    engine.wiki.compile_wiki()
    assert "tok Totals [review: S001 changed]" in _index(engine)
    assert engine.wiki.lint_wiki(log_event=False)["ok"] is True
    engine.chapters.write("notes", "Totals", "Text about taxes.", about=["S001"])
    assert "[review:" not in _index(engine)


def test_text_input_is_utf8_on_every_platform(monkeypatch):
    class Terminal(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO("è ✓".encode()), encoding="cp1252"))
    assert read_text_input(None) == "è ✓"
    monkeypatch.setattr(sys, "stdin", Terminal())
    assert read_text_input(None) == ""


# --- Indexes, compile and lint ---


def test_a_changed_specification_changes_only_its_pages_and_the_indexes(engine):
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Shipping")
    engine.wiki.compile_wiki()
    pages = {p: p.read_bytes() for p in engine.wiki.docs_root().rglob("*.md")}
    engine.update_node("S002", {"title": "Shipping costs"})
    result = engine.wiki.compile_wiki(log_event=False)
    changed = {
        path.relative_to(engine.wiki.docs_root()).as_posix()
        for path in engine.wiki.docs_root().rglob("*.md")
        if pages.get(path) != path.read_bytes()
    }
    assert changed == {
        "index.md", "index/entities.md", "index/overviews.md",
        "wiki/entities/s002-shipping-costs.md", "wiki/overviews/architecture.md", "wiki/overviews/traceability.md",
    }  # fmt: skip
    assert (result["changed"], result["pruned"]) == (3, 1)
    snapshot = engine.repo.compute_snapshot()
    holders = [p.name for p in engine.wiki.docs_root().rglob("*.md") if snapshot in p.read_text(encoding="utf-8")]
    assert holders == ["index.md"]


def test_lint_reports_every_listed_range_that_differs_from_the_page(engine):
    engine.wiki.compile_wiki()
    engine.chapters.write("notes", "First", _long(400))
    page = engine.wiki.wiki_dir() / "guides" / "notes.md"
    assert engine.wiki.lint_wiki(log_event=False)["wrong_ranges"] == []
    index = engine.wiki.index_path()
    index.write_text(_index(engine).replace("  - L", "  - L9"), encoding="utf-8")
    wrong = engine.wiki.lint_wiki(log_event=False)["wrong_ranges"]
    assert {item["source"] for item in wrong} == {"docs/index.md"} and len(wrong) == 2
    engine.wiki.rebuild_index_md()
    page.write_text(page.read_text(encoding="utf-8").replace("## First", "\n## First"), encoding="utf-8")
    report = engine.wiki.lint_wiki(log_event=False)
    assert {item["source"] for item in report["wrong_ranges"]} == {"docs/index.md", "wiki/guides/notes.md"}
    assert report["stale_pages"] == ["docs/wiki/guides/notes.md"] and report["ok"] is False


def test_long_tables_are_split_into_sections_named_by_their_ids(engine):
    for number in range(10, 40):
        engine.create_node(node_id=f"S{number:03}", kind=NodeKind.spec, title=f"Spec {number}")
    report = engine.renderer.render(view="traceability")
    assert "## Spec: S001 to S033" in report and "## Spec: S034 to S039" in report


def test_navigation_lists_the_indexes_and_guides(engine):
    engine.chapters.write("notes", "First", "Text.")
    groups = engine.wiki.list_pages()
    assert "index/entities.md" in [page["rel_path"] for page in groups["navigation"]]
    assert groups["guides"] == [{"rel_path": "wiki/guides/notes.md", "title": "Notes", "summary": "Text."}]


def test_the_dashboard_does_not_show_the_frontmatter(engine):
    engine.chapters.write("notes", "First", "Text.")
    page = "wiki/guides/notes.md"
    shown = engine.wiki.rewrite_links_for_ui(page, engine.wiki.read_page(page)["content"])
    assert shown.strip() == "# Notes\n\n## First\n\nText."


# --- Query and read ---


def test_query_returns_chapters_that_read_can_open(engine):
    engine.chapters.write("notes", "Parcel tracking", f"{_long()}\n\nThe courier sends a tracking code.")
    engine.chapters.write("notes", "Refunds", f"{_long()}\n\nMoney returns to the card.")
    code, data = _cli(engine, "wiki", "query", "where does the refund money go?", "--mode", "lexical", "--limit", "9")
    assert code == 0 and data["count"] == len(data["chapters"]) <= 5
    best = data["chapters"][0]
    assert best["read"] == "wiki/guides/notes.md#refunds" and best["title"] == "Refunds"
    by_id = _cli(engine, "wiki", "read", best["read"])[1]
    by_lines = _cli(engine, "wiki", "read", "notes", "--lines", best["lines"])[1]
    assert by_id["content"] == by_lines["content"] and by_id["lines"] == best["lines"]
    assert by_id["estimated_tokens"] == best["tokens"]
    assert "Money returns" in by_id["content"] and "courier" not in by_id["content"]
    assert _cli(engine, "wiki", "query", "!!!", "--mode", "lexical")[1]["count"] == 0

    # The chapter index follows the files, and a damaged one is rebuilt.
    engine.chapters.write("notes", "Refunds", "Vouchers only.")
    assert engine.wiki_queries.query("vouchers", mode="lexical")["chapters"][0]["title"] == "Refunds"
    (engine.repo.cache_dir / "chapters.db").write_bytes(b"damaged" * 500)
    assert engine.wiki_queries.query("vouchers", mode="lexical")["count"] == 1


def test_a_locked_chapter_index_is_reported_and_kept(engine, monkeypatch):
    engine.wiki_queries.query("order", mode="lexical")
    path = engine.repo.cache_dir / "chapters.db"

    def locked(*args):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(ChapterSearchIndex, "_search", locked)
    with pytest.raises(sqlite3.OperationalError):
        engine.wiki_queries.query("order", mode="lexical")
    assert path.is_file()


def test_related_nodes_are_followed_once_and_unknown_ones_are_left_out(engine):
    from groundcontrol.ir.models import EdgeType, SpecEdge

    for node_id in ("S002", "S003"):
        engine.create_node(node_id=node_id, kind=NodeKind.spec, title=f"Other {node_id}")
    engine.add_edge(source="S001", target="S002", edge_type=EdgeType.depends_on)
    engine.add_edge(source="S002", target="S003", edge_type=EdgeType.depends_on)
    engine.repo.save_edge(SpecEdge(id="E900", source="S001", target="S404", type=EdgeType.depends_on))
    found = engine.wiki_queries.query("order totals prices", mode="lexical", hops=2)["graph_neighbors"]
    assert [(item["id"], item["from_id"]) for item in found] == [("S002", "S001"), ("S003", "S002")]


def test_a_page_over_the_budget_returns_its_chapter_list_instead_of_cut_text(engine):
    for number in range(8):
        engine.chapters.write("notes", f"Chapter {number}", _long())
    levels = {
        level: _cli(engine, "wiki", "read", "notes", "--level", level)[1] for level in ("summary", "outline", "full")
    }
    assert levels["full"]["truncated"] is True
    assert levels["full"]["content"] == levels["outline"]["content"]
    assert levels["outline"]["content"].count("\n- L") == 8 and "Detail text. Detail text. Detail" in _long()
    tiny = _cli(engine, "wiki", "read", "notes", "--max-tokens", "60")[1]
    assert tiny["estimated_tokens"] <= 60 and tiny["content"].endswith("\n...") and "\n- L" in tiny["content"]
    smallest = _cli(engine, "wiki", "read", "notes", "--max-tokens", "1")[1]
    assert smallest["estimated_tokens"] <= 40
    plain = engine.wiki.docs_root() / "plain.md"
    plain.write_text(f"# Plain\n\n{_long()}", encoding="utf-8")
    cut = _cli(engine, "wiki", "read", "plain.md", "--max-tokens", "50")[1]
    assert cut["truncated"] is True and cut["content"].endswith("\n...")


def test_reading_rejects_unknown_chapters_and_lines(engine):
    engine.chapters.write("notes", "First step", "Text.")
    engine.chapters.write("notes", "Second step", "Text.")
    for target, message in (("notes#third", "Unknown chapter"), ("notes#step", "Ambiguous chapter")):
        code, data = _cli(engine, "wiki", "read", target)
        assert code == 2 and message in data["message"]
    for lines in ("x", "0-2", "5-2", "900-901"):
        assert _cli(engine, "wiki", "read", "notes", "--lines", lines)[0] == 2
    assert _cli(engine, "wiki", "read", "notes", "--lines", "L6-L900")[1]["content"].startswith("# Notes")
    assert read_chapter("# P\n\n## First step\n\nx", "first")["lines"] == "3-5"


# --- Activity and log ---


def _log_titles(engine: GroundControlEngine, action: str) -> list[dict]:
    return [entry for entry in engine.wiki.read_log() if entry["action"] == action]


def test_the_log_is_written_from_cli_use_without_query_texts(engine):
    engine.chapters.write("notes", "First", "Text.")
    _cli(engine, "wiki", "read", "notes#first")
    _cli(engine, "wiki", "read", "notes")
    _cli(engine, "wiki", "query", "zebra crossing", "--mode", "lexical")
    _cli(engine, "wiki", "query", "zebra crossing", "--mode", "lexical")
    assert engine.bootstrap()["wiki_unanswered_questions"] == ["zebra crossing"]
    _cli(engine, "wiki", "compile")
    log = engine.wiki.log_path().read_text(encoding="utf-8")
    assert "- Reads: 2, most read: notes (2)" in log
    assert "- Queries: 2, without results: 2" in log
    assert "zebra" not in log
    assert _log_titles(engine, "write")[0]["title"] == "Added chapter: Notes — First"

    # Nothing changed and nobody read: the log stays the same.
    _cli(engine, "wiki", "compile")
    assert engine.wiki.log_path().read_text(encoding="utf-8") == log


def test_lint_is_logged_only_when_its_result_changes(engine):
    engine.wiki.compile_wiki()
    for _ in range(3):
        _cli(engine, "wiki", "lint")
    assert len(_log_titles(engine, "lint")) == 1
    (engine.wiki.raw_dir() / "note.md").write_text("# Note\n", encoding="utf-8")
    assert _cli(engine, "wiki", "lint")[0] == 1
    assert _log_titles(engine, "lint")[0]["title"] == "Wiki lint FOUND 1 ISSUE(S)"


def test_commands_are_recorded_once_with_their_outcome(engine):
    _cli(engine, "status")
    _cli(engine, "wiki", "read", "missing")
    path = engine.project_root / ".spec" / "activity" / "activity.sqlite3"
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute("SELECT command, target, ok FROM commands ORDER BY number").fetchall()
    assert rows == [("status", "", 1), ("wiki.read", "missing", 0)]
    assert (path.parent / ".gitignore").read_text(encoding="utf-8") == "*\n"


def test_a_recording_failure_does_not_reach_the_command(engine):
    folder = engine.project_root / ".spec" / "activity"
    shutil.rmtree(folder)
    folder.write_text("not a folder", encoding="utf-8")
    assert _cli(engine, "status")[0] == 0
    (folder).unlink()
    folder.mkdir()
    (folder / "activity.sqlite3").write_bytes(b"damaged" * 500)
    assert _cli(engine, "status")[0] == 0
    assert engine.activity.take_usage() == []
    assert engine.activity.unanswered_questions() == []


def test_nothing_is_recorded_outside_a_project(tmp_path):
    assert runner.invoke(app, ["-p", str(tmp_path), "skills", "list"]).exit_code in (0, 1, 2)
    assert not (tmp_path / ".spec").exists()


# --- Search quality on this repository ---

# A question, and the page (`@ID`) or the words that answer it.
QUESTIONS = (
    ("What happens to the old pages if writing a wiki page fails?", "preserve previously valid documents on write failures"),
    ("Which exit code tells me a change waits for approval?", "Exit 3: approval pending"),
    ("Can I edit files in docs/raw after ingesting them?", "is strictly immutable once ingested"),
    ("Is a todo ID reused after deletion?", "without reusing the ID"),
    ("What weights does flow clustering use by default?", "(0.34, 0.33, 0.33)"),
    ("Why JSON files instead of SQLite as the source of truth?", "@DEC001"),
    ("Why is there no automatic conversion from Python to Lean?", "@DEC002"),
    ("Do line endings change the snapshot?", "normalize line endings"),
    ('What does the bugfix workflow do after a failed check?', 'verification -->|"check_failed"| implementation'),
    ("When does an audit reminder become due?", "@S061"),
    ("How are stale todo edits handled?", "submits a stale revision"),
    ("How is the search ranked when embeddings are not available?", "@THM009"),
    ("Who can approve changes to a protected specification?", "@S005"),
    ("Are application tests ever skipped by spec run?", "without silently skipping application tests"),
    ("How do I exclude a generated file from coverage?", "@S026"),
    ("What contrast ratio must dashboard text reach?", "4.5"),
    ("Can I hand-edit a compiled wiki page?", "Hand-editing compiled Layer 2 pages"),
    ("What does spec init do if AGENTS.md already exists?", "@S028"),
    ("How does deleting a project flow differ for humans and agents?", "@S054"),
    ("What is stored when a wiki compile fails?", "snapshot, failed phase and cause"),
    ("Does a snapshot change when only timestamps change?", "@THM018"),
    ("Which specs are proved in Lean and which only tested?", "@S014"),
    ("How are user preferences remembered between sessions?", "@S021"),
    ("What are requirements for a parent child spec cycle?", "@S003"),
)


def test_most_questions_about_this_repository_are_answered_by_the_first_three_chapters():
    engine = GroundControlEngine(Path(__file__).parents[1])

    def answered(question: str, answer: str) -> bool:
        for chapter in engine.wiki_queries.query(question, mode="lexical", limit=3)["chapters"]:
            text = engine.wiki.read_page_progressive(chapter["read"].split("#")[0], lines=chapter["lines"])["content"]
            if f"/{answer[1:].lower()}-" in chapter["read"] if answer.startswith("@") else answer in text:
                return True
        return False

    missed = [question for question, answer in QUESTIONS if not answered(question, answer)]
    assert len(missed) <= 7, missed


def test_the_outline_of_a_very_short_page_is_the_page():
    text = "# P\n\n## A\n\nx\n\n## B\n\ny\n"
    assert read_level(text, "outline", 2000, generated=False)["content"] == text
