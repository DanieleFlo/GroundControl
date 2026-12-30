"""Comprehensive tests for Karpathy LLM Wiki compilation, ingestion, querying, linting, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import EdgeType, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.wiki import slugify

runner = CliRunner()


def test_wiki_compile_ingest_query_lint_and_edge_cases(tmp_path: Path) -> None:
    assert slugify("Hello, World! 123") == "hello-world-123"
    assert slugify("!!!") == "untitled"

    eng = GroundControlEngine(tmp_path)
    eng.init_project(
        project_name="WikiDemo",
        description="Karpathy LLM Wiki demo",
        write_agents_md=False,
        write_docs=False,
    )

    # Empty state before compile
    assert eng.wiki.read_log() == []
    assert eng.wiki.list_pages()["navigation"] == []
    assert eng.wiki.read_page("../../etc/passwd")["ok"] is False
    assert eng.wiki.read_page("index.md")["ok"] is False

    # Seed entities, concepts, comparisons, code bindings, and edges
    eng.create_node(
        node_id="PRJ001",
        kind=NodeKind.project,
        title="Wiki Project",
        scope="wiki",
        payload={"intent": "Root project"},
    )
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Core Contract",
        scope="wiki.core",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Stable"),
        payload={"intent": "Enforce contract", "rules": ["Rule A"], "owner": "core-team"},
    )
    eng.create_node(
        node_id="C001",
        kind=NodeKind.invariant,
        title="Consistency Invariant",
        scope="wiki.core",
        parent_id="PRJ001",
        payload={"intent": "Never contradict"},
    )
    eng.create_node(
        node_id="DEC001",
        kind=NodeKind.decision,
        title="JSON vs SQLite Comparison",
        scope="wiki.storage",
        parent_id="PRJ001",
        payload={"rationale": "JSON authoritative with SQLite derived index"},
    )
    eng.add_edge(source="C001", target="S001", edge_type=EdgeType.constrains, reason="Applies globally")
    src = tmp_path / "mod.py"
    src.write_text("def run():\n    return 1\n", encoding="utf-8")
    eng.bindings.register_binding("S001", "mod.py", "mod.run")

    # Compile LLM Wiki
    comp = eng.wiki.compile_wiki()
    assert comp["counts"]["overviews"] == 7
    assert comp["counts"]["entities"] == 2
    assert comp["counts"]["concepts"] == 1
    assert comp["counts"]["comparisons"] == 1
    assert (tmp_path / "docs" / "index.md").is_file()
    assert (tmp_path / "docs" / "log.md").is_file()

    # Lint cleanly on freshly compiled wiki
    lint_ok = eng.wiki.lint_wiki()
    assert lint_ok["ok"] is True
    assert lint_ok["issues_count"] == 0

    # Delete a node and recompile -> prunes stale compiled page
    eng.create_node(node_id="S999", kind=NodeKind.spec, title="Temp Spec", parent_id="PRJ001")
    eng.wiki.compile_wiki(log_event=False)
    eng.delete_node("S999", bypass_approval=True)
    comp2 = eng.wiki.compile_wiki(log_event=False)
    assert comp2["pruned"] == 1

    # Ingest raw markdown source + binary source + immutability protection + missing file
    with pytest.raises(ValueError, match="not found"):
        eng.wiki.ingest_raw(tmp_path / "missing.md")

    raw_note = tmp_path / "research_note.md"
    raw_note.write_text("# Research Note\n\nImportant insights about LLM Wiki.\n", encoding="utf-8")
    ing = eng.wiki.ingest_raw(raw_note, title="Research Note", related_ids=["S001"])
    assert ing["raw_path"].startswith("docs/raw/")
    assert ing["summary_path"].startswith("docs/wiki/summaries/")

    # Re-ingesting same raw name is rejected (immutable Layer 1)
    with pytest.raises(ValueError, match="immutable"):
        eng.wiki.ingest_raw(raw_note, title="Research Note")

    # Binary raw source (no text excerpt)
    raw_bin = tmp_path / "diagram.png"
    raw_bin.write_bytes(b"\x89PNG\r\n")
    ing_bin = eng.wiki.ingest_raw(raw_bin, title="Diagram Asset")
    assert ing_bin["raw_path"].endswith(".png")

    # Query wiki (index-first + chapters)
    q_res = eng.wiki_queries.query("Core Contract", mode="lexical")
    assert q_res["index_present"] is True
    assert q_res["index_matches"]
    assert any("s001-core-contract" in chapter["read"] for chapter in q_res["chapters"])

    # List & read pages
    pages = eng.wiki.list_pages()
    assert len(pages["raw"]) == 2
    assert eng.wiki.read_page("index.md")["ok"] is True

    # Introduce all lint conditions: broken link, external link, unindexed page, orphan page,
    # missing raw summary, stale snapshot, and graph contradiction
    unindexed = tmp_path / "docs" / "wiki" / "entities" / "orphan-manual.md"
    unindexed.write_text(
        "---\nsnapshot: stale123\n---\n\n# Orphan Page\n\n"
        "[Broken](./does-not-exist.md) [External](https://example.com)\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "raw" / "unsummarized.md").write_text("# Raw Only\n", encoding="utf-8")
    eng.add_edge(source="S001", target="C001", edge_type=EdgeType.contradicts, reason="Conflict")
    lint_bad = eng.wiki.lint_wiki(log_event=False)
    assert lint_bad["ok"] is False
    assert lint_bad["broken_links"]
    assert lint_bad["unindexed_pages"]
    assert lint_bad["orphan_pages"]
    assert lint_bad["missing_raw_summaries"]
    assert lint_bad["stale_pages"]
    assert lint_bad["contradictions"]


def test_wiki_cli_commands(tmp_path: Path) -> None:
    p = str(tmp_path)
    assert runner.invoke(app, ["-p", p, "init", "--name", "CLIDocs"]).exit_code == 0
    assert (
        runner.invoke(
            app,
            [
                "-p",
                p,
                "node",
                "create",
                "--id",
                "S001",
                "--title",
                "Alpha",
                "--intent",
                "Alpha specification.",
                "--req",
                "REQ-01|The system SHALL satisfy alpha.",
                "--scenario",
                "Alpha check|Given ready|When run|Then passes",
            ],
        ).exit_code
        == 0
    )
    assert runner.invoke(app, ["-p", p, "wiki", "compile"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "wiki", "lint"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "wiki", "index"]).exit_code == 0

    raw_src = tmp_path / "brief.md"
    raw_src.write_text("# Brief\n\nSummary text.\n", encoding="utf-8")
    assert runner.invoke(app, ["-p", p, "wiki", "ingest", str(raw_src), "--related", "S001"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "wiki", "ingest", str(tmp_path / "missing.md")]).exit_code == 1

    res_q = runner.invoke(app, ["-p", p, "wiki", "query", "Alpha", "--mode", "lexical"])
    assert res_q.exit_code == 0
    assert json.loads(res_q.stdout)["data"]["index_present"] is True

    res_log = runner.invoke(app, ["-p", p, "wiki", "log"])
    assert res_log.exit_code == 0
    assert json.loads(res_log.stdout)["data"]["count"] >= 3

    # Break wiki lint -> exit code 1
    (tmp_path / "docs" / "raw" / "extra.md").write_text("# Unsummarized\n", encoding="utf-8")
    assert runner.invoke(app, ["-p", p, "wiki", "lint"]).exit_code == 1


def test_full_docs_and_agents_md_generation_from_ir(tmp_path: Path) -> None:
    """Verify clicking Generate Docs & AGENTS.md (or `generate_docs()`) reproduces all docs/ and root AGENTS.md from `.spec/`."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="GenDocsDemo", description="IR-generated docs & AGENTS.md", write_agents_md=False)

    # Reading AGENTS.md before generation fails cleanly
    assert eng.wiki.read_page("AGENTS.md")["ok"] is False

    eng.create_instruction(instruction="Keep everything strictly in English.", category="coding_convention")
    # Add both an advisory notification suggestion AND a resolved actionable suggestion
    eng.submit_suggestion(
        title="Advisory Note",
        problem="Minor UX friction",
        proposal="Polish label",
        category="ui",
        request_approval=False,
    )
    apr_res = eng.submit_suggestion(
        title="Actionable CLI Improvement",
        problem="Need inline patch flag",
        proposal="Add --patch option",
        category="cli",
        request_approval=True,
    )
    eng.approvals.approve(apr_res["approval_id"], selected_option="implement", note="Approved")

    # Generate all docs + AGENTS.md from IR
    gen = eng.generate_docs(include_agents_md=True)
    assert gen["agents_md"]["path"] == "AGENTS.md"
    assert gen["fts5_indexed"] > 0

    agents_read = eng.wiki.read_page("AGENTS.md")
    assert agents_read["ok"] is True
    assert "GenDocsDemo — Repository Agent Protocol" in agents_read["content"]
    assert "Keep everything strictly in English." in agents_read["content"]
    assert "spec coverage" in agents_read["content"]
    assert "spec formal list" in agents_read["content"]

    # Compiled agent-suggestions overview contains both actionable proposal & advisory notification
    sugg_page = eng.wiki.read_page("wiki/overviews/agent-suggestions.md")
    assert sugg_page["ok"] is True
    assert "Actionable CLI Improvement" in sugg_page["content"]
    assert "Advisory Note" in sugg_page["content"]

    # Navigation group exposes AGENTS.md for live preview in `/docs`
    nav_paths = [item["rel_path"] for item in eng.wiki.list_pages()["navigation"]]
    assert "AGENTS.md" in nav_paths

    # Verify `--no-agents-md` option skips regenerating AGENTS.md
    (tmp_path / "AGENTS.md").write_text("CUSTOM", encoding="utf-8")
    res_no = runner.invoke(app, ["-p", str(tmp_path), "wiki", "compile", "--no-agents-md"])
    assert res_no.exit_code == 0
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "CUSTOM"



def test_interrupted_publication_preserves_previous_wiki(tmp_path, monkeypatch):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Preserved")
    eng.wiki.compile_wiki()
    log = eng.wiki.log_path()
    prior_log = log.read_bytes()
    prior = {p: p.read_bytes() for p in tmp_path.rglob("*.md") if p != log}
    eng.create_node(node_id="S901", kind=NodeKind.spec, title="New page")
    original = Path.write_text

    def fail_page(path, *args, **kwargs):
        if path.name.startswith("s901-"):
            raise OSError("Simulated interruption")
        return original(path, *args, **kwargs)

    with monkeypatch.context() as context:
        context.setattr(Path, "write_text", fail_page)
        result = runner.invoke(app, ["-p", str(tmp_path), "wiki", "compile"])
        assert result.exit_code == 1
        assert "s901-new-page.md" in result.stdout
        assert {p: p.read_bytes() for p in tmp_path.rglob("*.md") if p != log} == prior

    first_failure_log = log.read_bytes()
    assert first_failure_log.startswith(prior_log)
    assert eng.wiki.read_log()[0]["action"] == "compile_failed"
    assert "Phase: stage_pages" in eng.wiki.read_log()[0]["details"]

    replace = Path.replace

    def fail_index(path, target):
        if target == eng.wiki.index_path():
            raise PermissionError("locked")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", fail_index)
    with pytest.raises(OSError, match="index.md"):
        eng.wiki.compile_wiki()
    assert {p: p.read_bytes() for p in tmp_path.rglob("*.md") if p != log} == prior
    assert log.read_bytes().startswith(first_failure_log)
    assert "Phase: publish" in eng.wiki.read_log()[0]["details"]


def test_compile_waits_for_a_page_that_is_being_read(tmp_path: Path, monkeypatch) -> None:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Busy", write_skills=False)
    replace, refused = Path.replace, []

    def being_read(path, target):
        if target not in refused:
            refused.append(target)
            error = PermissionError("Access is denied")
            error.winerror = 5
            raise error
        return replace(path, target)

    eng.create_node(node_id="S1", kind=NodeKind.spec, title="New page")
    monkeypatch.setattr(Path, "replace", being_read)
    eng.wiki.compile_wiki()
    assert eng.wiki.index_path() in refused
    assert "New page" in eng.wiki.category_index_dir().joinpath("entities.md").read_text(encoding="utf-8")


def test_node_pages_leave_out_sections_without_content(tmp_path: Path) -> None:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Pages", write_docs=False, write_skills=False)
    eng.create_node(
        node_id="C001",
        kind=NodeKind.concept,
        title="Bare Concept",
        payload={"spec_schema": "sdd-v1", "intent": "Explain it", "assumptions": ["One user"]},
    )
    eng.wiki.compile_wiki()
    page = eng.wiki.read_page_progressive("C001")["content"]
    assert page.count("Explain it") == 1
    assert "## Purpose" not in page
    assert "\n\n## Assumptions\n\n- One user\n\n---\nNavigation:" in page


def test_compile_reads_the_graph_a_fixed_number_of_times(tmp_path, monkeypatch):
    def reads_for(count: int) -> int:
        engine = GroundControlEngine(tmp_path / str(count))
        engine.init_project(project_name="Reads", write_agents_md=False, write_docs=False)
        for number in range(count):
            engine.create_node(node_id=f"S{number:03}", kind=NodeKind.spec, title=f"Spec {number}")
        list_nodes, calls = engine.repo.list_nodes, []
        monkeypatch.setattr(engine.repo, "list_nodes", lambda: calls.append(1) or list_nodes())
        engine.wiki.compile_wiki(log_event=False)
        return len(calls)

    assert reads_for(2) == reads_for(12)
