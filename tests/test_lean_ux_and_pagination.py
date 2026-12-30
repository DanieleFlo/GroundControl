"""Tests for live Lean 4 source extraction, rich /lean UX, and anti-infinite-scroll pagination (TSK-002)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from nicegui import ui
from nicegui.testing import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import EdgeType, NodeKind, PolicyConfig
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.graph import GraphService


def test_get_formal_artifact_extracts_live_lean_source_and_connections() -> None:
    """`get_formal_artifact` extracts formatted Lean 4 source, docstrings, line numbers, and dependency links."""
    repo_root = Path(__file__).resolve().parent.parent
    eng = GroundControlEngine(repo_root)

    # 1. Theorem artifact (`THM003` in `formal/GroundControl/Graph.lean`)
    thm = eng.get_formal_artifact("THM003")
    assert thm is not None
    assert "lean_source" in thm
    assert "theorem policy_inheritance_never_weakens" in thm["lean_source"]
    assert thm["lean_source_line_start"] is not None
    assert thm["lean_source_line_end"] >= thm["lean_source_line_start"]
    assert thm["lean_docstring"]
    assert any(d["id"] == "FM002" for d in thm["depends_on"])
    assert any(s["id"] == "S003" and s["binding_count"] >= 1 for s in thm["formalizes_details"])

    # 2. Formal model artifact (`FM001` in `formal/GroundControl/Core.lean`)
    mod = eng.get_formal_artifact("FM001")
    assert mod is not None
    assert "namespace GroundControl" in mod["lean_source"]
    assert mod["lean_source_line_start"] == 1
    assert mod["lean_source_line_end"] >= 50
    assert any(u["id"] == "FM002" for u in mod["used_by"])
    assert mod["depends_on"] == []


def test_formal_list_and_detail_agree_on_new_proofs():
    engine = GroundControlEngine(Path(__file__).resolve().parents[1])
    results = engine.list_formal_artifacts(kind="theorem")
    row = next(item for item in results["items"] if item["id"] == "THM032")
    detail = engine.get_formal_artifact(row["id"])
    assert detail["formalizes"] == row["formalizes"] == ["S020"]
    assert detail["toolchain"] == results["toolchain"]
    assert "theorem complexity_gate_monotone" in detail["lean_source"]
    assert "end GroundControl.Verification" not in detail["lean_source"]


def test_get_formal_artifact_handles_missing_lean_file_gracefully(tmp_path: Path) -> None:
    """Missing Lean source file or theorem name falls back gracefully without crashing."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="LeanFallback")
    eng.create_node(
        node_id="FM_MISS",
        kind=NodeKind.formal_model,
        title="Missing Model",
        payload={"path": "formal/NonExistent.lean", "module": "NonExistent"},
    )
    eng.create_node(
        node_id="THM_FALLBACK",
        kind=NodeKind.theorem,
        title="Unmatched Theorem",
        payload={
            "path": "formal/Real.lean",
            "lean_theorem": "Real.does_not_exist",
            "statement": "theorem fallback : True := trivial",
        },
    )
    eng.create_node(
        node_id="THM_STMT",
        kind=NodeKind.theorem,
        title="Statement-Only Theorem",
        payload={
            "path": "formal/Real.lean",
            "statement": "theorem real_thm : True := trivial",
        },
    )
    (tmp_path / "formal").mkdir()
    (tmp_path / "formal" / "Real.lean").write_text(
        "namespace Real\ntheorem real_thm : True := trivial\nend Real\n", encoding="utf-8"
    )

    missing = eng.get_formal_artifact("FM_MISS")
    assert missing is not None
    assert missing["lean_source"] == ""
    assert missing["lean_source_line_start"] is None

    unmatched = eng.get_formal_artifact("THM_FALLBACK")
    assert unmatched is not None
    assert "theorem fallback" in unmatched["lean_source"]

    stmt_only = eng.get_formal_artifact("THM_STMT")
    assert stmt_only is not None
    assert "theorem real_thm" in stmt_only["lean_source"]
    assert stmt_only["lean_source_line_start"] == 2


def _find_input_by_placeholder(user, substr: str) -> ui.input:
    for el in user.find(ui.input).elements:
        if substr in str(el._props.get("placeholder", "")):
            return el
    raise AssertionError(f"Input with placeholder containing {substr!r} not found")


def _find_select_by_option(user, option_key: str) -> ui.select:
    for el in user.find(ui.select).elements:
        if isinstance(el.options, dict) and option_key in el.options:
            return el
    raise AssertionError(f"Select with option {option_key!r} not found")


def test_lean_page_groups_by_module_and_renders_live_lean_source() -> None:
    """`/lean` groups formal artifacts by Lean module and renders formatted source & dependency links."""
    repo_root = Path(__file__).resolve().parent.parent
    configure_context(repo_root, read_only=True)

    async def _run() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            await user.open("/lean/THM003")
            await user.should_see("Lean & Formal Explorer")
            await user.should_see("GroundControl.Graph")
            await user.should_see("What This Proves")
            await user.should_see("Traceability & Connections")
            await user.should_see("Live Lean 4 Source")
            await user.should_see("FM002")
            await user.should_see("S003")
            await user.should_see("Conformance Tests")
            await user.should_see("T001")

            # Exercise search, kind, and grounding filters deterministically
            with user.client:
                lean_search = _find_input_by_placeholder(user, "module, or theorem")
                kind_sel = _find_select_by_option(user, "formal_model")
                role_sel = _find_select_by_option(user, "spec_grounded")
                lean_search.set_value("THM024")
            await user.should_see("THM024")

            with user.client:
                lean_search.set_value("")
                kind_sel.set_value("formal_model")
                role_sel.set_value("supporting")
            await user.should_see("GroundControl.Core (1)")

            with user.client:
                kind_sel.set_value("theorem")
                role_sel.set_value("ungrounded")
            await user.should_see("No Lean artifacts match")

            # Inspect FM001 formal model (`intent`, `Used By Downstream Lean Artifacts`, full Core.lean)
            await user.open("/lean/FM001")
            await user.should_see("Foundational Lean 4 types")
            await user.should_see("Used By Downstream Lean Artifacts")

    asyncio.run(_run())


def test_bindings_page_paginates_and_filters_large_lists(tmp_path: Path) -> None:
    """`/bindings` paginates large binding lists instead of rendering an unbounded vertical scroll."""
    funcs = "\n\n".join(f"def fn_{i}() -> int:\n    return {i}" for i in range(25))
    (tmp_path / "bigmod.py").write_text(funcs + "\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="BigBindings")
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Big Spec", parent_id="PRJ001")
    for i in range(25):
        eng.bindings.register_binding("S001", "bigmod.py", f"bigmod.fn_{i}")

    configure_context(tmp_path, read_only=False)

    async def _run() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            await user.open("/bindings")
            await user.should_see("Page 1 of 2")
            await user.should_see("bigmod.fn_0")

            # Advance to Page 2 and back to Page 1
            user.find("Next").click()
            await user.should_see("Page 2 of 2")
            await user.should_see("bigmod.fn_24")
            user.find("Previous").click()
            await user.should_see("Page 1 of 2")

            # Filter by symbol & status
            with user.client:
                search_in = _find_input_by_placeholder(user, "Filter by symbol")
                search_in.set_value("fn_19")
            await user.should_see("Page 1 of 1")
            await user.should_see("bigmod.fn_19")

            with user.client:
                status_sel = _find_select_by_option(user, "missing")
                status_sel.set_value("missing")
            await user.should_see("No bindings match")

    asyncio.run(_run())


def test_workflows_docs_verification_and_instructions_avoid_infinite_scroll(tmp_path: Path) -> None:
    """`/workflows` uses a single-workflow selector; `/docs`, `/verification`, `/instructions` stay bounded."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="AntiScroll")
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Protected Contract",
        parent_id="PRJ001",
    )
    eng.add_edge(source="PRJ001", target="S001", edge_type=EdgeType.parent_of)
    eng.generate_docs(include_agents_md=False)

    configure_context(tmp_path, read_only=False)

    async def _run() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)

            # /workflows: single workflow diagram selector (1 mermaid diagram on page instead of 7 stacked!)
            await user.open("/workflows")
            await user.should_see("Workflow Blueprint Explorer")
            mermaids = list(user.find(ui.mermaid).elements)
            assert len(mermaids) == 1
            with user.client:
                bp_sel = _find_select_by_option(user, "bugfix")
                bp_sel.set_value("bugfix")
            await user.should_see("(bugfix)")

            # /docs: collapsible wiki expansions + quick filter
            await user.open("/docs")
            await user.should_see("LLM Wiki & Documentation")
            expansions = list(user.find(ui.expansion).elements)
            assert len(expansions) >= 2
            with user.client:
                wiki_in = _find_input_by_placeholder(user, "Filter wiki pages")
                wiki_in.set_value("zzzz_nonexistent_page")
            await user.should_see("No wiki pages match")
            with user.client:
                wiki_in.set_value("")

            # /instructions: protected entities filter
            await user.open("/instructions")
            await user.should_see("Instructions & Governance")
            with user.client:
                prot_in = _find_input_by_placeholder(user, "Filter protected entities")
                prot_in.set_value("zzzz_none")
            await user.should_see("No protected specifications match")

            # /verification renders cleanly
            await user.open("/verification")
            await user.should_see("Verification & Runs")

    asyncio.run(_run())


def test_instructions_page_reads_the_graph_once_per_redraw(tmp_path: Path, monkeypatch) -> None:
    """More specifications must not mean more reads: each read opens every file of the graph (S033)."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="PolicyBatch", write_docs=False, write_skills=False)
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")
    for number in range(1, 13):
        eng.create_node(
            node_id=f"S{number:03d}",
            kind=NodeKind.contract,
            title=f"Protected {number}",
            parent_id="PRJ001",
            policy=PolicyConfig(mode="approval_required" if number % 2 else "mutable"),
        )
    configure_context(tmp_path, read_only=False)
    reads: list[int] = []
    index_graph = GraphService._index_graph
    monkeypatch.setattr(
        GraphService, "_index_graph", lambda self: (reads.append(1), index_graph(self))[1]
    )

    async def _run() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            await user.open("/instructions")
            await user.should_see("Instructions & Governance")
            with user.client:
                protected = _find_input_by_placeholder(user, "Filter protected entities")
                reads.clear()
                protected.set_value("Protected")
            assert len(reads) == 1
            shown = {link.text for link in user.find(ui.link).elements if "Protected" in link.text}
            assert shown == {f"S{number:03d} — Protected {number}" for number in range(1, 13, 2)}
            with user.client:
                protected.set_value("s003")
            shown = {link.text for link in user.find(ui.link).elements if "Protected" in link.text}
            assert shown == {"S003 — Protected 3"}

    asyncio.run(_run())
