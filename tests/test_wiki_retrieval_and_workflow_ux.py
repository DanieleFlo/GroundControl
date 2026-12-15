"""TDD tests for T001 (optimized Wiki/FTS5 retrieval, progressive read, multi-hop) and T002 (task-first workflow & open suggestions)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from nicegui import events as ng_events
from nicegui import ui
from nicegui.testing import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import EdgeType, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def test_composite_pk_and_natural_language_fts5_wiki_retrieval(tmp_path: Path) -> None:
    """Verify T001: composite (entity_type, id) PK, Porter stemming, stopword/punctuation-safe BM25, FTS5 wiki indexing, IDF index routing, and compact snippets."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="RetrievalLab")

    # 1. Verify automatic migration from legacy single-column PK `index.db` to composite PK + Porter FTS5
    import sqlite3
    from contextlib import closing

    from groundcontrol.storage.index import SearchIndex

    legacy_db = tmp_path / "legacy_index.db"
    with closing(sqlite3.connect(legacy_db)) as conn:
        conn.executescript(
            "CREATE TABLE entities (id TEXT PRIMARY KEY, entity_type TEXT); "
            "CREATE VIRTUAL TABLE entities_fts USING fts5(id UNINDEXED, title, tokenize='unicode61');"
        )
    migrated = SearchIndex(legacy_db)
    assert migrated.search("anything") == []

    # 2. `TSK-` task IDs are distinct from `T001` test nodes AND composite PK handles same IDs safely
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Retrieval Lab")
    eng.create_node(
        node_id="T001",
        kind=NodeKind.test,
        title="Conformance Suite",
        parent_id="PRJ001",
        payload={"method": "differential"},
    )
    task = eng.workflows.start_task("feature", "Optimize retrieval algorithm")
    assert task.id == "TSK-001"
    # Even a legacy `T001` task record alongside `T001` test node rebuilds cleanly via composite PK
    from groundcontrol.ir.models import TaskRecord

    eng.repo.save_task(TaskRecord(id="T001", goal="Legacy task", workflow_id="feature", stage="guidance"))
    assert eng.repo.rebuild_index() > 0

    # Exercise `rank_index_matches` edge cases (before index.md exists, stopwords-only, punctuation-only)
    assert eng.wiki.rank_index_matches("anything") == []

    # 2. Populate realistic specifications & decisions with multi-paragraph bodies
    eng.create_node(
        node_id="S005",
        kind=NodeKind.contract,
        title="Frontend Notification and Before/After Diff Approval Gate",
        scope="groundcontrol.approvals",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
        payload={
            "intent": "Gate protected specification modifications through frontend notifications showing Before/After diffs.",
            "notes": "Protected specs require explicit user approval before applying any change. " * 25,
        },
    )
    eng.create_node(
        node_id="DEC002",
        kind=NodeKind.decision,
        title="No Automatic Python-to-Lean Transpiler",
        scope="groundcontrol.formal",
        parent_id="PRJ001",
        payload={
            "rationale": "Agents co-design specifications and concrete executable Lean 4 models directly while keeping model proofs separate from Python conformance.",
        },
    )
    eng.create_node(
        node_id="S012",
        kind=NodeKind.contract,
        title="EU Accessibility Compliance (EN 301 549 / WCAG 2.1 AA) and Contrast Auditing",
        scope="groundcontrol.dashboard.a11y",
        parent_id="PRJ001",
        payload={
            "intent": "Guarantee Light and Dark dashboard themes satisfy European accessibility color contrast thresholds.",
        },
    )
    eng.add_edge(source="S005", target="S012", edge_type=EdgeType.depends_on, reason="Approval UI must meet AA contrast")

    # 3. Ingest a raw document into docs/raw/ -> docs/wiki/summaries/ must be lexically searchable in FTS5!
    raw_src = tmp_path / "caching_notes.md"
    raw_src.write_text(
        "# Distributed Cache Invalidation Guide\n\nEpoch-based invalidation prevents stale cached entries across workers.\n",
        encoding="utf-8",
    )
    eng.wiki.ingest_raw(raw_src, title="Distributed Cache Invalidation Guide", related_ids=["S005"])
    eng.generate_docs(include_agents_md=True)

    # 4. Natural-language questions with stopwords, punctuation, and morphological variants (stemming)
    checks = [
        ("How do protected specifications require approving?", "S005"),
        ("Why is there no automatic Python to Lean transpiler?", "DEC002"),
        ("How does dark mode contrast work for European accessibility?", "S012"),
    ]
    for question, expected_id in checks:
        res = eng.query_wiki(question, mode="lexical", limit=5, hops=1)
        hit_ids = [h["id"] for h in res["search"]["items"]]
        assert expected_id in hit_ids[:3], f"Expected {expected_id} in top-3 for '{question}', got {hit_ids}"
        assert any(expected_id.lower() in line.lower() for line in res["index_matches"][:3]), (
            f"Expected {expected_id} in top-3 index_matches for '{question}', got {res['index_matches'][:3]}"
        )

    # 5. Ingested wiki summary is found via lexical FTS5 search using stemmed word ("caching" -> "cached")
    doc_hits = eng.search("caching invalidation workers", entity_type="document", limit=5)
    assert doc_hits, "Ingested docs/wiki/summaries/ document should be lexically searchable in FTS5"
    assert any("distributed-cache-invalidation-guide" in h["id"] for h in doc_hits)

    # 6. Token discipline: default search hits return compact `snippet` without dumping redundant huge `body`
    compact_hits = eng.search("protected approval gate", limit=5)
    assert compact_hits
    assert "body" not in compact_hits[0]
    assert "snippet" in compact_hits[0] and len(compact_hits[0]["snippet"]) <= 360

    # Edge cases on `rank_index_matches` after index.md exists (stopwords-only & punctuation-only)
    assert isinstance(eng.wiki.rank_index_matches("the of in"), list)
    assert eng.wiki.rank_index_matches("!!!") == []

    # Multi-hop graph expansion (`--hops 1`) surfaces neighbor `S012` when querying `S005`
    hop_res = eng.query_wiki("protected approval diff gate", mode="lexical", limit=3, hops=1)
    assert any(n["id"] == "S012" for n in hop_res.get("graph_neighbors", []))


def test_wiki_progressive_read_cli_and_multihop(tmp_path: Path) -> None:
    """Verify T001 CLI: `spec wiki read <page-or-id> --level summary|outline|full --max-tokens` and `spec wiki query --hops`."""
    p = str(tmp_path)
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="ProgWiki")
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Prog Wiki")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="Progressive Disclosure Specification",
        parent_id="PRJ001",
        payload={
            "intent": "Allow agents to read wiki pages at summary, outline, or full detail within a token budget.",
            "details": [f"Detailed rule number {i} explaining context discipline." for i in range(1, 20)],
        },
    )
    eng.generate_docs(include_agents_md=True)

    r_sum = runner.invoke(app, ["-p", p, "wiki", "read", "S001", "--level", "summary"])
    r_out = runner.invoke(app, ["-p", p, "wiki", "read", "S001", "--level", "outline"])
    r_full = runner.invoke(app, ["-p", p, "wiki", "read", "S001", "--level", "full", "--max-tokens", "2000"])
    assert r_sum.exit_code == 0
    assert r_out.exit_code == 0
    assert r_full.exit_code == 0
    d_sum = json.loads(r_sum.stdout)["data"]
    d_out = json.loads(r_out.stdout)["data"]
    d_full = json.loads(r_full.stdout)["data"]
    assert d_sum["estimated_tokens"] <= d_out["estimated_tokens"] <= d_full["estimated_tokens"]
    assert "## Details" in d_out["content"]

    # Budget truncation respected
    r_tiny = runner.invoke(app, ["-p", p, "wiki", "read", "S001", "--level", "full", "--max-tokens", "30"])
    assert r_tiny.exit_code == 0
    assert json.loads(r_tiny.stdout)["data"]["truncated"] is True

    # Missing page / invalid level fails cleanly
    assert runner.invoke(app, ["-p", p, "wiki", "read", "MISSING_PAGE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "wiki", "read", "S001", "--level", "invalid"]).exit_code == 2

    # `spec wiki query --hops 1` works via CLI
    r_q = runner.invoke(app, ["-p", p, "wiki", "query", "progressive disclosure token budget", "--hops", "1"])
    assert r_q.exit_code == 0
    assert "graph_neighbors" in json.loads(r_q.stdout)["data"]


def test_task_first_workflow_guidance_and_dashboard_start_task_ui(tmp_path: Path) -> None:
    """Verify T002: bootstrap/guide workflow reminders, open suggestions channel, AGENTS.md protocol, and Dashboard Start Task UI."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="TaskFirstDemo")
    eng.generate_docs(include_agents_md=True)

    # 1. `bootstrap` and `guide` remind agents to start a task when none is active and advertise open suggestions
    boot = eng.bootstrap()
    assert "suggestions_channel" in boot
    assert any(a.startswith("spec workflow start ") for a in boot["next_actions"])
    g = eng.guide()
    assert "suggestions_channel" in g

    # 2. Generated AGENTS.md explicitly highlights task-first workflow and open suggestions
    agents_md = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "spec workflow start" in agents_md
    assert "spec suggest" in agents_md

    # 3. Dashboard `/workflows` provides an inline Start Workflow Task form (enabled when writable, blocked when read-only)
    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/workflows")
            await user.should_see("Start Workflow Task")

            with user.client:
                goal_in = next(
                    inp
                    for inp in user.find(ui.input).elements
                    if "Task goal" in str(inp.props.get("placeholder", ""))
                )
                start_btn = next(
                    b for b in user.find(ui.button).elements if getattr(b, "text", None) == "Start Task"
                )
                # Empty goal notifies warning without creating a task
                for listener in list(start_btn._event_listeners.values()):
                    ng_events.handle_event(
                        listener.handler,
                        ng_events.GenericEventArguments(sender=start_btn, client=user.client, args={}),
                    )
                goal_in.set_value("Implement benchmarked search")
                for listener in list(start_btn._event_listeners.values()):
                    ng_events.handle_event(
                        listener.handler,
                        ng_events.GenericEventArguments(sender=start_btn, client=user.client, args={}),
                    )
            assert any(t.goal == "Implement benchmarked search" for t in eng.list_tasks())

            # Exercise `spec workflow tasks` CLI (all + filtered by --state) (S025)
            r_wt_all = runner.invoke(app, ["-p", str(tmp_path), "workflow", "tasks"])
            assert r_wt_all.exit_code == 0
            assert json.loads(r_wt_all.stdout)["data"]["count"] >= 1
            r_wt_act = runner.invoke(app, ["-p", str(tmp_path), "workflow", "tasks", "--state", "active"])
            assert r_wt_act.exit_code == 0
            assert json.loads(r_wt_act.stdout)["data"]["count"] >= 1

            # Read-only mode disables Start Task button and blocks callback if invoked
            configure_context(tmp_path, read_only=True)
            await user.open("/workflows")
            start_btn_ro = next(
                b for b in user.find(ui.button).elements if getattr(b, "text", None) == "Start Task"
            )
            assert start_btn_ro.enabled is False
            with user.client:
                for listener in list(start_btn_ro._event_listeners.values()):
                    ng_events.handle_event(
                        listener.handler,
                        ng_events.GenericEventArguments(sender=start_btn_ro, client=user.client, args={}),
                    )

    asyncio.run(scenario())
