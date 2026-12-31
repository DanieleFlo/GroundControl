"""Comprehensive tests for file, symbol, region, and inline code exclusions (`S026`, `THM026`, `/exclusions`)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app as cli_app
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import ExclusionKind, ExclusionScope, NodeKind
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.exclusions import (
    _extract_public_symbols,
    _matches_path_glob,
    parse_inline_directives,
)

runner = CliRunner()


def _setup_sample_workspace(tmp_path: Path) -> GroundControlEngine:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "generated").mkdir()
    (tmp_path / "src" / "generated" / "auto.py").write_text(
        "def gen_fn() -> int:\n    return 1\n", encoding="utf-8"
    )
    (tmp_path / "src" / "app.py").write_text(
        "def required_fn() -> int:\n"
        "    return 10\n\n"
        "def debug_helper() -> int:\n"
        "    return 20\n\n"
        "def region_fn() -> int:\n"
        "    return 30\n\n"
        "def inline_ignored_fn() -> int:  # groundcontrol: ignore\n"
        "    return 40\n\n"
        "# groundcontrol: ignore-start\n"
        "def block_ignored_a() -> int:\n"
        "    return 50\n\n"
        "class BlockIgnoredB:\n"
        "    pass\n"
        "# groundcontrol: ignore-end\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "ignored_whole.py").write_text(
        "# groundcontrol: ignore-file\n"
        "def skipped_whole_file_fn() -> int:\n"
        "    return 99\n",
        encoding="utf-8",
    )
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "public.md").write_text("# Public Guide\nVisible content.\n", encoding="utf-8")
    (tmp_path / "docs" / "secret_draft.md").write_text("# Draft\nExcluded from search.\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="ExclusionsDemo")
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["src"]
    eng.repo.save_config(cfg)
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Core App", parent_id="PRJ001")
    eng.bindings.register_binding("S001", "src/app.py", "app.required_fn")
    return eng


def test_exclusion_rules_inline_directives_conservation_and_validation(tmp_path: Path) -> None:
    """Verify path_glob, symbol_pattern, code_region, inline directives, THM026 conservation, and validation."""
    eng = _setup_sample_workspace(tmp_path)

    # Validation errors: empty reason, empty pattern, absolute path, path traversal, .spec/ protection, invalid regions
    with pytest.raises(ValueError, match="reason"):
        eng.add_exclusion(
            kind=ExclusionKind.path_glob, pattern="src/generated/**", reason="   ", bypass_approval=True
        )
    with pytest.raises(ValueError, match="empty"):
        eng.add_exclusion(
            kind=ExclusionKind.path_glob, pattern="   ", reason="Empty pattern", bypass_approval=True
        )
    with pytest.raises(ValueError, match="relative"):
        eng.add_exclusion(
            kind=ExclusionKind.path_glob, pattern="/etc/passwd", reason="Absolute path", bypass_approval=True
        )
    with pytest.raises(ValueError, match="traversal|outside|relative"):
        eng.add_exclusion(
            kind=ExclusionKind.path_glob, pattern="../outside.py", reason="Bad path", bypass_approval=True
        )
    with pytest.raises(ValueError, match=r"\.spec"):
        eng.add_exclusion(
            kind=ExclusionKind.path_glob, pattern=".spec/**", reason="Cannot ignore IR", bypass_approval=True
        )
    with pytest.raises(ValueError, match="code_region"):
        eng.add_exclusion(
            kind=ExclusionKind.code_region, pattern="src/app.py:20-5", reason="Inverted range", bypass_approval=True
        )
    with pytest.raises(ValueError, match="code_region"):
        eng.add_exclusion(
            kind=ExclusionKind.code_region, pattern="src/app.py", reason="Missing lines", bypass_approval=True
        )
    with pytest.raises(ValueError, match="code_region"):
        eng.add_exclusion(
            kind=ExclusionKind.code_region, pattern="../escape.py:1-5", reason="Escapes root", bypass_approval=True
        )
    with pytest.raises(ValueError, match=r"\.spec"):
        eng.add_exclusion(
            kind=ExclusionKind.code_region, pattern=".spec/config.json:1-5", reason="Protects .spec", bypass_approval=True
        )

    # Edge cases for glob matching, tokenize error, decorator/above-line ignore, unclosed ignore-start, and AST helpers
    assert _matches_path_glob("./src/generated/a.py", "./src/generated/**") is True
    assert _matches_path_glob("src/generated", "src/generated/**") is True
    assert _matches_path_glob("src/sub/auto.py", "**/auto.py") is True
    assert _matches_path_glob("auto.py", "**/auto.py") is True
    assert _matches_path_glob("other.py", "**/auto.py") is False
    assert _matches_path_glob(".spec/config.json", "**/*") is False
    assert eng.exclusions.match_symbol_exclusion(".spec/x.py", "x.f", "f", 1, 2) is None
    assert parse_inline_directives("bad.py", '# groundcontrol: ignore\nx = ("unterminated\n')["directives"] == []
    above_info = parse_inline_directives(
        "dec.py",
        "# groundcontrol: ignore\ndef fn_after_comment():\n    pass\n# groundcontrol: ignore-start\ndef until_eof():\n    pass\n",
    )
    assert 2 in above_info["ignored_lines"]
    assert above_info["ignored_ranges"] == [(4, 6)]
    assert _extract_public_symbols("bad.py", "def broken(:\n") == []
    assert [s["qualified_name"] for s in _extract_public_symbols("src/pkg/__init__.py", "def _priv(): pass\ndef pub(): pass\n")] == ["pkg.pub"]

    # Before adding rules: inline directives already exclude 4 symbols (1 ignore + 2 block + 1 ignore-file)
    cov_before = eng.bindings.coverage_summary()
    assert cov_before["inline_ignored_symbols_count"] == 4
    assert cov_before["total_required_symbols"] + cov_before["excluded_symbols_count"] == (
        cov_before["total_discovered_symbols"]
    )
    assert cov_before["coverage_pct"] < 100.0

    # Snapshot changes deterministically when adding exclusion rules
    snap_before = eng.repo.compute_snapshot()
    r1 = eng.add_exclusion(
        kind=ExclusionKind.path_glob,
        pattern="src/generated/**",
        applies_to=ExclusionScope.all,
        reason="Auto-generated bindings",
        bypass_approval=True,
    )
    r2 = eng.add_exclusion(
        kind=ExclusionKind.symbol_pattern,
        pattern="*.debug_helper",
        applies_to=ExclusionScope.coverage,
        reason="Local debug helper",
        bypass_approval=True,
    )
    r3 = eng.add_exclusion(
        kind=ExclusionKind.code_region,
        pattern="src/app.py:7-8",
        applies_to=ExclusionScope.coverage,
        reason="Temporary scaffold region",
        bypass_approval=True,
    )
    r4 = eng.add_exclusion(
        kind=ExclusionKind.path_glob,
        pattern="docs/secret_draft.md",
        applies_to=ExclusionScope.search,
        reason="Exclude internal draft from RAG search",
        bypass_approval=True,
    )
    assert eng.repo.compute_snapshot() != snap_before
    assert r1["status"] == "applied"
    assert r2["status"] == "applied"
    assert r3["status"] == "applied"
    assert r4["status"] == "applied"

    # Now coverage reaches 100.0% while transparently reporting every excluded symbol (THM026)
    cov_after = eng.bindings.coverage_summary()
    assert cov_after["coverage_pct"] == 100.0
    assert cov_after["total_required_symbols"] == 1
    assert cov_after["excluded_symbols_count"] == 7
    assert cov_after["rule_excluded_symbols_count"] == 3
    assert cov_after["inline_ignored_symbols_count"] == 4
    assert cov_after["total_required_symbols"] + cov_after["excluded_symbols_count"] == (
        cov_after["total_discovered_symbols"]
    )

    # Search exclusion filters out docs/secret_draft.md from docs listing & RAG search
    md_paths = [eng.repo.relative_posix(p) for p in eng.repo.list_markdown_docs()]
    assert "docs/public.md" in md_paths
    assert "docs/secret_draft.md" not in md_paths

    # Disabling a rule restores its symbols to required coverage (`THM026`: disabled rule never matches)
    eng.toggle_exclusion(r2["rule"]["id"], enabled=False, bypass_approval=True)
    cov_disabled = eng.bindings.coverage_summary()
    assert cov_disabled["total_required_symbols"] == 2
    assert any(u["qualified_name"] == "app.debug_helper" for u in cov_disabled["uncovered_symbols"])

    # Preview reports rule matches, inline directives, and counts (also tolerates missing dirs & _private.py)
    (tmp_path / "src" / "_internal.py").write_text("def hidden(): return 0\n", encoding="utf-8")
    cfg_extra = eng.get_config()
    cfg_extra.required_coverage_paths.append("nonexistent_dir")
    eng.repo.save_config(cfg_extra)
    preview = eng.preview_exclusions()
    assert preview["summary"]["active_rules"] == 3
    assert preview["summary"]["total_rules"] == 4
    assert preview["summary"]["inline_directives_count"] >= 3
    assert any(f["path"] == "src/generated/auto.py" for f in preview["excluded_files"])

    # Bulk bind_module respects exclusions (only binds unexcluded debug_helper, skipping inline/region excluded fns)
    bulk = eng.bind_module("S001", "src/app.py")
    assert [b.qualified_name for b in bulk] == ["app.debug_helper"]

    # Remove rule works and rejects unknown IDs (both gated and direct executors)
    rem = eng.remove_exclusion(r4["rule"]["id"], bypass_approval=True)
    assert rem["status"] == "applied"
    with pytest.raises(ValueError, match="not found"):
        eng.remove_exclusion("EXC-999", bypass_approval=True)
    with pytest.raises(ValueError, match="not found"):
        eng.toggle_exclusion("EXC-999", enabled=False, bypass_approval=True)
    with pytest.raises(ValueError, match="not found"):
        eng.exclusions.execute_toggle_rule("EXC-999", enabled=True)
    with pytest.raises(ValueError, match="not found"):
        eng.exclusions.execute_remove_rule("EXC-999")


def test_exclusions_hitl_approval_gate_and_cli_commands(tmp_path: Path) -> None:
    """Agent CLI `spec ignore add|toggle|remove` respects HITL `process_modification` approval gate."""
    eng = _setup_sample_workspace(tmp_path)

    # 1. Agent runs `spec ignore add` -> gated behind `/approvals` (`process_modification`)
    res = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "ignore",
            "add",
            "--kind",
            "path_glob",
            "--pattern",
            "src/generated/**",
            "--reason",
            "Generated code",
        ],
    )
    assert res.exit_code == 3
    data = json.loads(res.stdout)["data"]
    assert data["status"] == "pending_approval"
    apr_id = data["approval_id"]

    # Approve via CLI -> rule is materialized
    apr_res = runner.invoke(
        cli_app, ["--project", str(tmp_path), "approvals", "approve", apr_id]
    )
    assert apr_res.exit_code == 0
    assert len(eng.list_exclusions()) == 1
    rule_id = eng.list_exclusions()[0].id

    # 2. `spec ignore list` & `spec ignore preview`
    lst = runner.invoke(cli_app, ["--project", str(tmp_path), "ignore", "list"])
    assert lst.exit_code == 0
    assert json.loads(lst.stdout)["data"]["count"] == 1

    prv = runner.invoke(cli_app, ["--project", str(tmp_path), "ignore", "preview"])
    assert prv.exit_code == 0
    assert json.loads(prv.stdout)["data"]["summary"]["active_rules"] == 1

    # 3. `spec ignore toggle` & `spec ignore remove` go through HITL gate and execute cleanly on approve
    tog = runner.invoke(
        cli_app, ["--project", str(tmp_path), "ignore", "toggle", rule_id, "--disable"]
    )
    assert tog.exit_code == 3
    tog_apr = json.loads(tog.stdout)["data"]["approval_id"]
    eng.approvals.approve(tog_apr)
    assert eng.list_exclusions()[0].enabled is False

    rem = runner.invoke(
        cli_app,
        ["--project", str(tmp_path), "ignore", "remove", rule_id, "--reason", "No longer needed"],
    )
    assert rem.exit_code == 3
    rem_apr = json.loads(rem.stdout)["data"]["approval_id"]
    eng.approvals.approve(rem_apr)
    assert eng.list_exclusions() == []

    # 4. CLI error paths (invalid add, ambiguous toggle, missing rule on toggle/remove -> exit code 2 per S008)
    assert runner.invoke(
        cli_app,
        ["--project", str(tmp_path), "ignore", "add", "--kind", "path_glob", "--pattern", ".spec/**", "--reason", "Bad"],
    ).exit_code == 2
    assert runner.invoke(
        cli_app, ["--project", str(tmp_path), "ignore", "toggle", "EXC-001"]
    ).exit_code == 2
    assert runner.invoke(
        cli_app, ["--project", str(tmp_path), "ignore", "toggle", "EXC-999", "--enable"]
    ).exit_code == 2
    assert runner.invoke(
        cli_app, ["--project", str(tmp_path), "ignore", "remove", "EXC-999"]
    ).exit_code == 2


def test_exclusions_dedicated_frontend_page_and_readonly_mode(tmp_path: Path) -> None:
    """`/exclusions` manages rules, live preview, inline directives, pagination, and `--read-only`."""
    _setup_sample_workspace(tmp_path)
    configure_context(tmp_path, read_only=False)

    async def _run_rw() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            await user.open("/exclusions")
            await user.should_see("Exclusions & Ignore Rules")
            await user.should_see("Add Exclusion Rule")
            await user.should_see("Inline Ignore Directives")

            # Exercise kind selector placeholder update, empty/invalid preview, and validation error on Add Rule
            with user.client:
                kind_sel = next(
                    el
                    for el in user.find(ui.select).elements
                    if isinstance(el.options, dict) and ExclusionKind.code_region.value in el.options and "all" not in el.options
                )
                pat_in = next(
                    el
                    for el in user.find(ui.input).elements
                    if "src/generated/**" in str(el._props.get("placeholder", ""))
                )
                reason_in = next(
                    el
                    for el in user.find(ui.input).elements
                    if "Why should" in str(el._props.get("placeholder", ""))
                )
                kind_sel.set_value(ExclusionKind.code_region.value)
                kind_sel.set_value(ExclusionKind.path_glob.value)
            user.find("Preview Impact").click()
            with user.client:
                pat_in.set_value("../outside.py")
            user.find("Preview Impact").click()
            user.find("Add Rule").click()

            # Add a valid rule via the UI form
            with user.client:
                pat_in.set_value("src/generated/**")
                reason_in.set_value("Generated files excluded via FE")
            user.find("Preview Impact").click()
            await user.should_see("src/generated/auto.py")
            user.find("Add Rule").click()
            await user.should_see("EXC-001")
            await user.should_see("Generated files excluded via FE")

            # Exercise rule filter with non-matching search
            with user.client:
                rule_filter = next(
                    el
                    for el in user.find(ui.input).elements
                    if "Filter rules by ID" in str(el._props.get("placeholder", ""))
                )
                rule_filter.set_value("zzzz_no_match")
            await user.should_see("No exclusion rules match")
            with user.client:
                rule_filter.set_value("")

            # Switch tabs to Live Excluded Preview (incl. non-matching filter) & Inline Directives
            user.find("Live Excluded Preview").click()
            await user.should_see("app.inline_ignored_fn")
            with user.client:
                prev_filter = next(
                    el
                    for el in user.find(ui.input).elements
                    if "Filter excluded files" in str(el._props.get("placeholder", ""))
                )
                prev_filter.set_value("zzzz_none")
            await user.should_see("No excluded files or symbols match this filter")
            with user.client:
                prev_filter.set_value("")

            user.find("Inline Directives Guide").click()
            await user.should_see("# groundcontrol: ignore-start")

            # Also verify /bindings shows transparent excluded count link
            await user.open("/bindings")
            await user.should_see("excluded -> Manage")

            # Return to /exclusions, toggle & delete rule
            await user.open("/exclusions")
            user.find("Disable").click()
            await user.should_see("DISABLED")
            user.find("Enable").click()
            await user.should_see("ACTIVE")
            user.find("Delete").click()
            await user.should_see("No exclusion rules configured yet")

    asyncio.run(_run_rw())

    # Verify --read-only disables mutating actions (even with an existing rule & zero inline directives)
    (tmp_path / "src" / "app.py").write_text("def clean_only() -> int:\n    return 1\n", encoding="utf-8")
    (tmp_path / "src" / "ignored_whole.py").unlink()
    eng = GroundControlEngine(tmp_path)
    eng.add_exclusion(
        kind=ExclusionKind.path_glob,
        pattern="src/generated/**",
        reason="Read-only test rule",
        bypass_approval=True,
    )
    configure_context(tmp_path, read_only=True)

    async def _run_ro() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            await user.open("/exclusions")
            await user.should_see("READ-ONLY")
            add_btn = next(iter(user.find("Add Rule").elements))
            assert add_btn._props.get("disable") is True
            # Trigger disabled button listener directly to cover read-only guard branch
            with user.client:
                for listener in list(add_btn._event_listeners.values()):
                    if listener.type == "click":
                        listener.handler(None)
            user.find("Inline Directives Guide").click()
            await user.should_see("No inline `# groundcontrol: ignore*` directives detected")

    asyncio.run(_run_ro())
