"""Tests for S028 / THM028: single-command non-destructive init, bundled skills, and AGENTS.md discovery."""

from __future__ import annotations

import ast
import json
import re
import sys
import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol import __version__
from groundcontrol.cli.app import app
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.skills import (
    BUNDLED_SKILL_NAMES,
    ConflictMode,
    SkillService,
    SkillTarget,
    parse_skill_frontmatter,
)

ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()


def _cli_json(project_root: Path, args: list[str]) -> tuple[int, dict]:
    result = runner.invoke(app, ["--project", str(project_root), *args])
    payload = json.loads(result.stdout) if result.stdout.strip().startswith("{") else {}
    return result.exit_code, payload


def test_pyproject_exposes_groundcontrol_and_spec_entrypoints() -> None:
    pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    scripts = data["project"]["scripts"]
    assert scripts["spec"] == "groundcontrol.cli.app:main"
    assert scripts["groundcontrol"] == "groundcontrol.cli.app:main"


def test_every_file_states_the_same_version() -> None:
    """The wheel, the CLI, the citation and the download instructions name one version."""
    root = Path(__file__).resolve().parents[1]
    package = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert package["version"] == __version__
    assert f"\nversion: {__version__}\n" in (root / "CITATION.cff").read_text(encoding="utf-8")
    wheels = re.findall(r"groundcontrol-(\d[\w.]*)-py3", (root / "docs/usage.md").read_text(encoding="utf-8"))
    assert wheels and set(wheels) == {__version__}


def test_bundled_skills_catalog_and_frontmatter() -> None:
    skills = SkillService.list_bundled_skills()
    names = [s["name"] for s in skills]
    assert len(names) == 8
    assert set(names) == set(BUNDLED_SKILL_NAMES)
    assert "groundcontrol-dashboard-ui" not in names
    for skill in skills:
        assert skill["description"].strip()
        assert skill["managed"] is True
        assert skill["content"].startswith("---")
        meta = parse_skill_frontmatter(skill["content"])
        assert meta["name"] == skill["name"]
        assert meta["description"] == skill["description"]
        assert meta["managed_by"] == "groundcontrol"


def test_repo_has_local_dashboard_ui_skill_plus_eight_core_skills() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    service = SkillService(repo_root)
    installed = service.discover_installed_skills(target=SkillTarget.agents)
    installed_names = {s["name"] for s in installed}
    assert set(BUNDLED_SKILL_NAMES).issubset(installed_names)
    assert "groundcontrol-dashboard-ui" in installed_names
    local_skill = next(s for s in installed if s["name"] == "groundcontrol-dashboard-ui")
    assert local_skill["managed"] is False


def test_fresh_single_command_init_bootstraps_everything_without_warnings(tmp_path: Path) -> None:
    code, payload = _cli_json(
        tmp_path,
        ["init", "--name", "AlphaApp", "--description", "Demo project"],
    )
    assert code == 0
    assert payload["ok"] is True
    data = payload["data"]

    assert data["project_name"] == "AlphaApp"
    assert data["has_warnings"] is False
    assert data["warnings"] == []
    assert data["agents_md_created"] is True
    assert data["agents_md_action"] == "created"
    assert data["skills_target"] == "agents"
    assert len(data["skills_created"]) == 8
    assert data["skills_replaced"] == []
    assert data["skills_skipped"] == []

    # Storage, docs wiki, skills, and AGENTS.md all exist
    assert (tmp_path / ".spec" / "config.json").exists()
    assert (tmp_path / "docs" / "raw").is_dir()
    assert (tmp_path / "docs" / "wiki").is_dir()
    assert (tmp_path / "docs" / "index.md").exists()
    assert (tmp_path / "docs" / "log.md").exists()
    assert (tmp_path / "AGENTS.md").exists()

    for skill_name in BUNDLED_SKILL_NAMES:
        skill_path = tmp_path / ".agents" / "skills" / skill_name / "SKILL.md"
        assert skill_path.exists()

    agents_text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "## Agent Skills" in agents_text
    for skill_name in BUNDLED_SKILL_NAMES:
        assert f".agents/skills/{skill_name}/SKILL.md" in agents_text

    # Bootstrap exposes discovered skills summary
    b_code, b_payload = _cli_json(tmp_path, ["bootstrap"])
    assert b_code == 0
    assert b_payload["data"]["skills"]["installed_count"] == 8
    assert b_payload["data"]["skills"]["bundled_count"] == 8


def test_non_destructive_init_warns_per_existing_file_with_actionable_commands(
    tmp_path: Path,
) -> None:
    # Pre-create existing files that MUST NOT be overwritten
    existing_agents = "# My Custom Team Agents Guide\n\nKeep this intact.\n"
    (tmp_path / "AGENTS.md").write_text(existing_agents, encoding="utf-8")

    existing_index = "# Existing Docs Index\n"
    (tmp_path / "docs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "index.md").write_text(existing_index, encoding="utf-8")
    existing_log = "# Existing Log\n"
    (tmp_path / "docs" / "log.md").write_text(existing_log, encoding="utf-8")

    existing_skill_path = (
        tmp_path / ".agents" / "skills" / "groundcontrol-sdd-specs" / "SKILL.md"
    )
    existing_skill_path.parent.mkdir(parents=True, exist_ok=True)
    custom_override = "---\nname: groundcontrol-sdd-specs\ndescription: Custom local copy\nmanaged-by: groundcontrol\n---\n\nCustom body\n"
    existing_skill_path.write_text(custom_override, encoding="utf-8")

    # Also add a user custom non-managed skill
    user_skill_path = tmp_path / ".agents" / "skills" / "my-team-deploy" / "SKILL.md"
    user_skill_path.parent.mkdir(parents=True, exist_ok=True)
    user_skill_content = "---\nname: my-team-deploy\ndescription: Team deploy guide\n---\n\nDeploy steps\n"
    user_skill_path.write_text(user_skill_content, encoding="utf-8")

    code, payload = _cli_json(tmp_path, ["init", "--name", "ExistingRepo"])
    assert code == 0
    data = payload["data"]

    # Every pre-existing file was preserved byte-for-byte
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == existing_agents
    assert (tmp_path / "docs" / "index.md").read_text(encoding="utf-8") == existing_index
    assert (tmp_path / "docs" / "log.md").read_text(encoding="utf-8") == existing_log
    assert existing_skill_path.read_text(encoding="utf-8") == custom_override
    assert user_skill_path.read_text(encoding="utf-8") == user_skill_content

    # Missing 7 bundled skills WERE created
    assert len(data["skills_created"]) == 7
    assert data["agents_md_created"] is False
    assert data["agents_md_action"] == "warned_existing"
    assert data["has_warnings"] is True

    warn_by_path = {w["path"]: w for w in data["warnings"]}
    assert "AGENTS.md" in warn_by_path
    assert "docs/index.md" in warn_by_path
    assert "docs/log.md" in warn_by_path
    assert ".agents/skills/groundcontrol-sdd-specs/SKILL.md" in warn_by_path

    # Every warning includes actionable suggested commands
    for warn in data["warnings"]:
        assert warn["message"]
        assert len(warn["suggested_commands"]) >= 1
        for cmd in warn["suggested_commands"]:
            assert cmd["command"]
            assert cmd["description"]

    agents_cmds = [c["command"] for c in warn_by_path["AGENTS.md"]["suggested_commands"]]
    assert any("--agents-mode append" in c for c in agents_cmds)
    assert any("--agents-mode replace" in c for c in agents_cmds)

    skill_cmds = [
        c["command"]
        for c in warn_by_path[".agents/skills/groundcontrol-sdd-specs/SKILL.md"][
            "suggested_commands"
        ]
    ]
    assert any("--skills-mode replace" in c for c in skill_cmds)

    # Re-running init now also warns about .spec/config.json without overwriting it
    code2, payload2 = _cli_json(tmp_path, ["init", "--name", "ShouldNotOverwrite"])
    assert code2 == 0
    warn_paths_2 = {w["path"] for w in payload2["data"]["warnings"]}
    assert ".spec/config.json" in warn_paths_2
    assert GroundControlEngine(tmp_path).get_config().project_name == "ExistingRepo"


def test_init_append_replace_and_skip_modes(tmp_path: Path) -> None:
    original_agents = "# Existing Instructions\n\nDo not delete me.\n"
    (tmp_path / "AGENTS.md").write_text(original_agents, encoding="utf-8")

    # 1. Append mode preserves original content verbatim and adds GroundControl block
    code, payload = _cli_json(
        tmp_path,
        ["init", "--name", "AppendRepo", "--agents-mode", "append"],
    )
    assert code == 0
    assert payload["data"]["agents_md_action"] == "appended"
    appended_text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert appended_text.startswith(original_agents.rstrip())
    assert "<!-- groundcontrol:start -->" in appended_text
    assert "<!-- groundcontrol:end -->" in appended_text
    assert "## Agent Skills" in appended_text

    # Re-appending updates the marked block idempotently without duplicating it
    code_again, _ = _cli_json(
        tmp_path,
        [
            "init",
            "--name",
            "AppendRepo",
            "--agents-mode",
            "append",
            "--config-mode",
            "skip",
            "--docs-mode",
            "skip",
            "--skills-mode",
            "skip",
        ],
    )
    assert code_again == 0
    appended_again = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert appended_again.count("<!-- groundcontrol:start -->") == 1
    assert appended_again.startswith(original_agents.rstrip())

    # 2. Replace mode replaces AGENTS.md, config, docs, and managed skills cleanly
    code_rep, payload_rep = _cli_json(
        tmp_path,
        [
            "init",
            "--name",
            "ReplacedRepo",
            "--agents-mode",
            "replace",
            "--config-mode",
            "replace",
            "--docs-mode",
            "replace",
            "--skills-mode",
            "replace",
        ],
    )
    assert code_rep == 0
    assert payload_rep["data"]["agents_md_action"] == "replaced"
    assert payload_rep["data"]["has_warnings"] is False
    assert GroundControlEngine(tmp_path).get_config().project_name == "ReplacedRepo"
    replaced_agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert replaced_agents.startswith("# ReplacedRepo — Repository Agent Protocol")


def test_skills_target_claude_and_all_and_custom_skill_protection(tmp_path: Path) -> None:
    # Create a custom non-managed file occupying a managed skill path (edge case from THM028)
    custom_conflict = (
        tmp_path / ".agents" / "skills" / "groundcontrol-architecture" / "SKILL.md"
    )
    custom_conflict.parent.mkdir(parents=True, exist_ok=True)
    custom_body = "---\nname: groundcontrol-architecture\ndescription: User owned override\n---\n\nDo not touch.\n"
    custom_conflict.write_text(custom_body, encoding="utf-8")

    # Even with --skills-mode replace, a non-managed user skill is NEVER overwritten
    code, payload = _cli_json(
        tmp_path,
        [
            "init",
            "--name",
            "DualTarget",
            "--skills-target",
            "all",
            "--skills-mode",
            "replace",
        ],
    )
    assert code == 0
    data = payload["data"]
    assert custom_conflict.read_text(encoding="utf-8") == custom_body
    assert any(
        w["path"] == ".agents/skills/groundcontrol-architecture/SKILL.md"
        for w in data["warnings"]
    )
    # All 8 skills materialized under .claude/skills/ as well
    for skill_name in BUNDLED_SKILL_NAMES:
        assert (tmp_path / ".claude" / "skills" / skill_name / "SKILL.md").exists()

    # CLI `spec skills list` and `spec skills sync`
    l_code, l_payload = _cli_json(tmp_path, ["skills", "list", "--target", "all"])
    assert l_code == 0
    assert len(l_payload["data"]["bundled"]) == 8
    assert len(l_payload["data"]["installed"]) == 16

    s_code, s_payload = _cli_json(tmp_path, ["skills", "sync", "--target", "claude"])
    assert s_code == 0
    assert s_payload["data"]["has_warnings"] is True
    assert len(s_payload["data"]["warnings"]) == 8

    sf_code, sf_payload = _cli_json(
        tmp_path, ["skills", "sync", "--target", "claude", "--force"]
    )
    assert sf_code == 0
    assert sf_payload["data"]["has_warnings"] is False
    assert len(sf_payload["data"]["replaced"]) == 8


def test_init_no_skills_and_no_docs_and_invalid_modes(tmp_path: Path) -> None:
    code, payload = _cli_json(
        tmp_path,
        ["init", "--no-skills", "--no-docs", "--no-agents-md"],
    )
    assert code == 0
    assert not (tmp_path / ".agents").exists()
    assert not (tmp_path / "docs").exists()
    assert not (tmp_path / "AGENTS.md").exists()
    assert payload["data"]["agents_md_action"] == "disabled"

    # Invalid modes rejected with exit code 2
    bad_code, bad_payload = _cli_json(tmp_path, ["init", "--agents-mode", "destroy"])
    assert bad_code == 2
    assert bad_payload["ok"] is False

    bad_target_code, bad_target_payload = _cli_json(
        tmp_path, ["skills", "list", "--target", "invalid"]
    )
    assert bad_target_code == 2
    assert bad_target_payload["ok"] is False


def test_thm028_conformance_non_destructive_conflict_safety(tmp_path: Path) -> None:
    """Differential conformance test matching Lean 4 THM028 (`init_non_destructive_conflict_safety`)."""
    service = SkillService(tmp_path)
    # Missing files are created cleanly with zero warnings across all modes
    res_fresh = service.sync_skills(target=SkillTarget.agents, conflict_mode=ConflictMode.warn)
    assert len(res_fresh["created"]) == 8
    assert res_fresh["warnings"] == []

    # Under warn mode, every pre-existing file is preserved byte-for-byte with a remediation warning
    target_file = tmp_path / ".agents" / "skills" / "groundcontrol-llm-wiki" / "SKILL.md"
    sentinel = "---\nname: groundcontrol-llm-wiki\ndescription: Sentinel\nmanaged-by: groundcontrol\n---\n\nSentinel\n"
    target_file.write_text(sentinel, encoding="utf-8")

    res_warn = service.sync_skills(target=SkillTarget.agents, conflict_mode=ConflictMode.warn)
    assert target_file.read_text(encoding="utf-8") == sentinel
    assert len(res_warn["warnings"]) == 8
    assert all(len(w["suggested_commands"]) >= 1 for w in res_warn["warnings"])

    # Under skip mode, pre-existing files are preserved silently with zero warnings
    res_skip = service.sync_skills(target=SkillTarget.agents, conflict_mode=ConflictMode.skip)
    assert target_file.read_text(encoding="utf-8") == sentinel
    assert res_skip["warnings"] == []
    assert len(res_skip["skipped"]) == 8

    # Invalid mode raises ValueError
    with pytest.raises(ValueError, match="Unsupported"):
        service.sync_skills(target="bogus")  # type: ignore[arg-type]

    # Disallowed append mode on skills sync raises ValueError
    with pytest.raises(ValueError, match="Unsupported"):
        service.sync_skills(conflict_mode=ConflictMode.append)


def test_skills_and_init_edge_cases_for_full_coverage(tmp_path: Path) -> None:
    # 1. Frontmatter without delimiter and directory without SKILL.md
    assert parse_skill_frontmatter("# Plain markdown without frontmatter\n") == {
        "name": "",
        "description": "",
        "managed_by": "",
        "scope": "",
    }
    empty_skill_dir = tmp_path / ".agents" / "skills" / "empty-dir"
    empty_skill_dir.mkdir(parents=True)
    assert SkillService(tmp_path).discover_installed_skills() == []

    # 2. Render AGENTS.md when no skills are installed yet
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="NoSkillsYet", write_skills=False, write_docs=False)
    rendered = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "No workspace skills installed yet" in rendered

    # 3. Partial existing docs (index.md exists while log.md does not, and vice versa) + agents_mode=skip
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "index.md").write_text("# Pre-existing index\n", encoding="utf-8")
    res_partial_1 = eng.init_project(
        project_name="NoSkillsYet",
        write_skills=False,
        agents_mode="skip",
        config_mode="skip",
        docs_mode="warn",
    )
    assert res_partial_1["agents_md_action"] == "skipped"
    assert "docs/log.md" in res_partial_1["docs_created"]
    assert "docs/index.md" in res_partial_1["docs_skipped"]
    assert any(w["path"] == "docs/index.md" for w in res_partial_1["warnings"])

    # Now remove index.md and keep log.md to hit the complementary branch
    (docs_dir / "index.md").unlink()
    res_partial_2 = eng.init_project(
        project_name="NoSkillsYet",
        write_skills=False,
        agents_mode="skip",
        config_mode="skip",
        docs_mode="warn",
    )
    assert "docs/index.md" in res_partial_2["docs_created"]
    assert "docs/log.md" in res_partial_2["docs_skipped"]

    # 4. CLI `skills sync` invalid target returns exit code 2
    bad_sync_code, bad_sync_payload = _cli_json(tmp_path, ["skills", "sync", "--target", "bogus"])
    assert bad_sync_code == 2
    assert bad_sync_payload["ok"] is False

    # 5. Dashboard `/docs` page renders empty-wiki state cleanly when initialized with --no-docs
    import asyncio

    from nicegui.testing import user_simulation

    from groundcontrol.dashboard import app as dash_app
    from groundcontrol.dashboard.state import configure_context

    empty_root = tmp_path / "empty_docs_ui"
    empty_root.mkdir()
    ui_eng = GroundControlEngine(empty_root)
    ui_eng.init_project(
        project_name="EmptyDocsUI", write_docs=False, write_agents_md=False
    )
    assert ui_eng.wiki.stale_pages_count() == 0
    assert ui_eng.wiki.index.rank("anything") == []

    async def _run() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            configure_context(empty_root)
            await user.open("/docs")
            await user.should_see("LLM Wiki not compiled yet.")

    asyncio.run(_run())

def test_consumer_init_keeps_maintainer_policy_local(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shop")
    guidance = [tmp_path / "AGENTS.md", *tmp_path.glob(".agents/skills/*/SKILL.md"),
                *tmp_path.glob(".spec/workflows/*.json")]
    assert len(guidance) == 16
    for path in guidance:
        text = path.read_text(encoding="utf8")
        for marker in ("src/groundcontrol", "engine.repo.", "I013", "I014",
                       "groundcontrol-dashboard-ui", "tests/test_accessibility.py"):
            assert marker not in text, path
    assert not engine.list_tasks()
    assert not engine.list_nodes()


def test_the_command_line_imports_only_declared_packages() -> None:
    """A package that another one happens to install can disappear with its next version."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    declared = {re.split(r"[^\w-]", line)[0].replace("-", "_") for line in project["dependencies"]}
    package = ROOT / "src" / "groundcontrol"
    imported = {
        (name.split(".")[0], path.relative_to(package).as_posix())
        for path in package.rglob("*.py")
        if "dashboard" not in path.relative_to(package).parts
        for node in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(node, ast.Import | ast.ImportFrom)
        for name in ([node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names])
    }
    known = declared | set(sys.stdlib_module_names) | {"groundcontrol"}
    assert not {entry for entry in imported if entry[0] not in known}
