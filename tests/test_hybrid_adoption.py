"""Tests for S041 (pytest detection), S042 (safe repo adoption), and S043 (C/C++/CUDA bindings)."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from nicegui.testing.user_simulation import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.dashboard.app import register_all_pages
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import BindingStatus, CheckStatus, NodeKind
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def _make_project(root: Path) -> GroundControlEngine:
    eng = GroundControlEngine(root)
    eng.init_project(project_name="HybridTest")
    tests = root / "tests"
    tests.mkdir(exist_ok=True)
    (tests / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    return eng


# ---------------------------------------------------------------------------
# Task 1 (S041): Robust pytest command detection & JUnit XML conformance
# ---------------------------------------------------------------------------


def test_is_pytest_command_variants():
    from groundcontrol.services.compiler import is_pytest_command

    positive = [
        ["pytest"],
        ["pytest", "tests/test_a.py"],
        [".venv/bin/pytest", "tests/test_a.py"],
        ["/usr/bin/pytest", "-q"],
        [r".venv\Scripts\pytest.exe", "tests/test_a.py"],
        ["py.test", "-q"],
        ["python", "-m", "pytest", "tests/"],
        [".venv/bin/python", "-m", "pytest"],
        ["python", "-mpytest"],
        ["uv", "run", "pytest", "tests/"],
        ["uv", "run", "--no-sync", ".venv/bin/pytest", "-q"],
        ["uv", "run", "python", "-m", "pytest"],
        ["poetry", "run", "pytest"],
    ]
    for cmd in positive:
        assert is_pytest_command(cmd, "pytest") is True, f"Expected True for {cmd}"

    negative = [
        ([], "pytest"),
        (["python", "-m", "unittest"], "pytest"),
        (["ctest", "--output-on-failure"], "pytest"),
        (["pytest"], "ctest"),
        (["uv", "run", "python", "script.py"], "pytest"),
    ]
    for cmd, run_name in negative:
        assert is_pytest_command(cmd, run_name) is False, f"Expected False for {cmd} / {run_name}"


def test_explicit_pytest_path_and_non_pytest_conformance(tmp_path: Path):
    eng = _make_project(tmp_path)
    diff_path = "tests/test_diff.py"
    (tmp_path / diff_path).write_text("def test_diff():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    eng.create_node(
        node_id="T001",
        kind=NodeKind.test,
        title="Differential conformance",
        payload={"method": "differential", "path": diff_path},
    )

    # Locate the actual pytest executable next to sys.executable
    py_dir = Path(sys.executable).parent
    pytest_exe = py_dir / ("pytest.exe" if sys.platform == "win32" else "pytest")
    assert pytest_exe.is_file()

    cfg = eng.get_config()
    cfg.testing.command = [str(pytest_exe), "tests"]
    eng.repo.save_config(cfg)

    rec = eng.compiler.run()
    assert rec.ok, rec.diagnostics
    assert rec.checks["conformance"] == CheckStatus.passed
    assert "--junitxml" in rec.test_command

    # Existing user --junitxml and -o junit_family=... should not be duplicated
    custom_xml = tmp_path / "custom_junit.xml"
    cfg.testing.command = [
        str(pytest_exe),
        "tests",
        f"--junitxml={custom_xml}",
        "-o",
        "junit_family=xunit1",
    ]
    eng.repo.save_config(cfg)
    rec_custom = eng.compiler.run()
    assert rec_custom.ok, rec_custom.diagnostics
    assert rec_custom.checks["conformance"] == CheckStatus.passed
    assert sum(1 for a in rec_custom.test_command if a.startswith("--junitxml")) == 1
    assert sum(1 for a in rec_custom.test_command if "junit_family=" in a) == 1

    # Space-separated --junitxml <path> also avoids duplication and collects evidence
    custom_xml2 = tmp_path / "custom_junit_2.xml"
    cfg.testing.command = [str(pytest_exe), "tests", "--junitxml", str(custom_xml2)]
    eng.repo.save_config(cfg)
    rec_custom2 = eng.compiler.run()
    assert rec_custom2.ok, rec_custom2.diagnostics
    assert rec_custom2.checks["conformance"] == CheckStatus.passed
    assert sum(1 for a in rec_custom2.test_command if a == "--junitxml") == 1

    # Unrecognized non-pytest command emits explicit CONFORMANCE_RUNNER_UNSUPPORTED diagnostic
    cfg.testing.command = [sys.executable, "-c", "print('ok')"]
    eng.repo.save_config(cfg)
    rec_non_pytest = eng.compiler.run()
    assert not rec_non_pytest.ok
    assert rec_non_pytest.checks["conformance"] == CheckStatus.failed
    assert any(d.reason == "CONFORMANCE_RUNNER_UNSUPPORTED" for d in rec_non_pytest.diagnostics)


# ---------------------------------------------------------------------------
# Task 2A (S042): --docs-dir, --formal-dir, list_markdown_docs, manage_agents_md
# ---------------------------------------------------------------------------


def test_init_custom_docs_formal_dir_and_protected_agents_md(tmp_path: Path):
    # Pre-existing repository files that must never be clobbered
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "INDEX.md").write_text("# Existing Repo Index\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("# Hand-written Repo Agents\n", encoding="utf-8")

    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "init",
            "--name",
            "DS4",
            "--docs-dir",
            "docs/groundcontrol",
            "--formal-dir",
            "proofs",
            "--no-agents-md",
        ],
    )
    assert res.exit_code == 0, res.stdout
    payload = json.loads(res.stdout)
    assert payload["ok"] is True
    assert payload["data"]["docs_dir"] == "docs/groundcontrol"
    assert payload["data"]["formal_dir"] == "proofs"
    assert payload["data"]["manage_agents_md"] is False

    # Existing docs/INDEX.md and AGENTS.md untouched
    assert (tmp_path / "docs" / "INDEX.md").read_text(encoding="utf-8") == "# Existing Repo Index\n"
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# Hand-written Repo Agents\n"
    assert (tmp_path / "docs" / "groundcontrol" / "index.md").is_file()
    assert (tmp_path / "docs" / "groundcontrol" / "log.md").is_file()
    assert not (tmp_path / "docs" / "log.md").exists()

    eng = GroundControlEngine(tmp_path)
    cfg = eng.get_config()
    assert cfg.docs_dir == "docs/groundcontrol"
    assert cfg.formal_dir == "proofs"
    assert cfg.manage_agents_md is False

    # list_markdown_docs scans cfg.docs_dir (not hardcoded docs/)
    (tmp_path / "custom_wiki").mkdir()
    (tmp_path / "custom_wiki" / "guide.md").write_text("# Custom Guide\n", encoding="utf-8")
    cfg.docs_dir = "custom_wiki"
    eng.repo.save_config(cfg)
    listed = {eng.repo.relative_posix(p) for p in eng.repo.list_markdown_docs()}
    assert "custom_wiki/guide.md" in listed
    assert "docs/INDEX.md" not in listed

    # Restore docs/groundcontrol and verify `spec wiki compile` respects manage_agents_md=False
    cfg.docs_dir = "docs/groundcontrol"
    eng.repo.save_config(cfg)
    comp = runner.invoke(app, ["--project", str(tmp_path), "wiki", "compile"])
    assert comp.exit_code == 0, comp.stdout
    comp_data = json.loads(comp.stdout)["data"]
    assert comp_data["agents_md"] is None
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# Hand-written Repo Agents\n"

    # --agents-mode skip also sets manage_agents_md=False
    repo2 = tmp_path / "repo_skip"
    repo2.mkdir()
    (repo2 / "AGENTS.md").write_text("# Manual\n", encoding="utf-8")
    res_skip = runner.invoke(
        app, ["--project", str(repo2), "init", "--agents-mode", "skip", "--no-skills"]
    )
    assert res_skip.exit_code == 0, res_skip.stdout
    assert GroundControlEngine(repo2).get_config().manage_agents_md is False

    # Path traversal in --docs-dir / --formal-dir is rejected
    bad = runner.invoke(app, ["--project", str(tmp_path), "init", "--docs-dir", "../outside"])
    assert bad.exit_code != 0


def test_dashboard_docs_compile_preserves_agents_md(tmp_path: Path):
    eng = GroundControlEngine(tmp_path)
    (tmp_path / "AGENTS.md").write_text("# Custom Manual AGENTS\n", encoding="utf-8")
    eng.init_project(
        project_name="DocsSafe",
        docs_dir="docs/groundcontrol",
        write_agents_md=False,
        write_skills=False,
    )
    assert eng.get_config().manage_agents_md is False

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            register_all_pages(force=True)
            await user.open("/docs")
            await user.should_see("Generate Docs")
            user.find("Generate Docs").click()
            await user.should_see("AGENTS.md preserved")

    asyncio.run(scenario())
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# Custom Manual AGENTS\n"


# ---------------------------------------------------------------------------
# Task 2B (S043): C / C++ / CUDA / Metal symbol bindings
# ---------------------------------------------------------------------------


def test_c_cpp_cuda_symbol_binding_grounding_and_lock_invalidation(tmp_path: Path):
    eng = _make_project(tmp_path)
    native = tmp_path / "native"
    native.mkdir()

    hdr = native / "ds4_qwen4_reclaim_plan.h"
    hdr.write_text(
        """#pragma once
#include <cstdint>

namespace qwen4_reclaim {

struct ReclaimPlan {
    int pages;
    int budget;
};

/* Block comment with fake { braces } and fake_fn() */
inline ReclaimPlan build_plan(int pages, int budget) {
    // Line comment with } brace
    const char* tag = "reclaim {plan}";
    if (pages > budget) {
        return {budget, budget};
    }
    return {pages, budget};
}

class Planner {
public:
    int compute(int x) const {
        return x + 1;
    }
};

} // namespace qwen4_reclaim
""",
        encoding="utf-8",
    )

    c_src = native / "ds4_image.c"
    c_src.write_text(
        """#include <stddef.h>

typedef struct ds4_img_cfg {
    int width;
    int height;
} ds4_img_cfg_t;

enum ds4_mode {
    DS4_FAST = 0,
    DS4_ACCURATE = 1
};

int ds4_image_qwen3vl_plan(const ds4_img_cfg_t *cfg);

int ds4_image_qwen3vl_plan(const ds4_img_cfg_t *cfg) {
    if (!cfg) {
        return -1;
    }
    return cfg->width * cfg->height;
}
""",
        encoding="utf-8",
    )

    cu_src = native / "reclaim_kernel.cu"
    cu_src.write_text(
        """__global__ void reclaim_kernel(float *buf, int n) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    if (idx < n) {
        buf[idx] = 0.0f;
    }
}
""",
        encoding="utf-8",
    )

    mm_src = native / "metal_bridge.mm"
    mm_src.write_text(
        """namespace metal {
int submit_command(int queue_id) {
    return queue_id;
}
}
""",
        encoding="utf-8",
    )

    # Create leaf specs and bind via CLI and service
    eng.create_node(node_id="S005", kind=NodeKind.spec, title="Qwen4 reclaim plan")
    eng.create_node(node_id="S006", kind=NodeKind.spec, title="Qwen3VL image plan")
    eng.create_node(node_id="S007", kind=NodeKind.spec, title="CUDA reclaim kernel")
    eng.create_node(node_id="S008", kind=NodeKind.spec, title="Metal bridge")

    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "bind",
            "S005",
            "--path",
            "native/ds4_qwen4_reclaim_plan.h",
            "--symbol",
            "qwen4_reclaim::build_plan",
            "--kind",
            "function",
        ],
    )
    assert res.exit_code == 0, res.stdout
    b_cpp = eng.bindings.get_binding(json.loads(res.stdout)["data"]["id"])
    assert b_cpp is not None
    assert b_cpp.status == BindingStatus.resolved
    assert b_cpp.line_start is not None and b_cpp.line_end is not None
    assert b_cpp.line_start < b_cpp.line_end
    assert b_cpp.source_hash and b_cpp.ast_hash and b_cpp.signature_hash

    b_struct = eng.bindings.register_binding(
        "S005", "native/ds4_qwen4_reclaim_plan.h", "qwen4_reclaim::ReclaimPlan", kind="struct"
    )
    assert b_struct.status == BindingStatus.resolved

    b_method = eng.bindings.register_binding(
        "S005", "native/ds4_qwen4_reclaim_plan.h", "qwen4_reclaim::Planner::compute", kind="method"
    )
    assert b_method.status == BindingStatus.resolved

    # Forward declaration + definition resolves cleanly (not ambiguous)
    b_c = eng.bindings.register_binding("S006", "native/ds4_image.c", "ds4_image_qwen3vl_plan")
    assert b_c.status == BindingStatus.resolved
    assert b_c.line_start == 15

    b_enum = eng.bindings.register_binding("S006", "native/ds4_image.c", "ds4_mode")
    assert b_enum.status == BindingStatus.resolved

    b_cu = eng.bindings.register_binding("S007", "native/reclaim_kernel.cu", "reclaim_kernel")
    assert b_cu.status == BindingStatus.resolved
    assert b_cu.language == "cuda"

    b_mm = eng.bindings.register_binding("S008", "native/metal_bridge.mm", "metal::submit_command")
    assert b_mm.status == BindingStatus.resolved
    assert b_mm.language == "objc"

    # Grounding & complexity checks with required_coverage_paths containing native + python dir
    py_dir = tmp_path / "pypkg"
    py_dir.mkdir()
    (py_dir / "helper.py").write_text("def py_helper():\n    return 1\n", encoding="utf-8")
    (py_dir / "sidecar.c").write_text("int unrequired_c(void) { return 0; }\n", encoding="utf-8")
    eng.bindings.register_binding("S005", "pypkg/helper.py", "pypkg.helper.py_helper")

    cfg = eng.get_config()
    cfg.required_coverage_paths = ["pypkg", "native"]
    eng.repo.save_config(cfg)

    insp = eng.inspect()
    assert insp["ok"], insp["diagnostics"]
    assert insp["grounding"]["spec"]["ungrounded_specs"] == []
    assert not any(d["code"] in ("E501", "E502", "E505") for d in insp["diagnostics"])

    run1 = eng.compiler.run()
    assert run1.ok, run1.diagnostics
    assert eng.status()["is_verified"]

    # Comment-only edit preserves ast_hash while modifying source_hash
    orig_ast = b_cpp.ast_hash
    hdr.write_text(
        hdr.read_text(encoding="utf-8").replace("Line comment with } brace", "Updated comment"),
        encoding="utf-8",
    )
    refreshed_comment = eng.bindings.resolve_binding(b_cpp)
    assert refreshed_comment.ast_hash == orig_ast

    # Functional body change changes ast_hash and invalidates spec.lock
    hdr.write_text(
        hdr.read_text(encoding="utf-8").replace("return {pages, budget};", "return {pages + 1, budget};"),
        encoding="utf-8",
    )
    assert not eng.status()["is_verified"]
    run_locked = eng.compiler.run(check_locked=True)
    assert not run_locked.ok
    assert any(d.reason == "SYMBOL_CHANGED_SINCE_VERIFIED_RUN" for d in run_locked.diagnostics)

    # Opt-in non-Python coverage enforcement via required_coverage_extensions
    cfg.required_coverage_extensions = [".py", ".c"]
    eng.repo.save_config(cfg)
    cov_optin = eng.bindings.coverage_summary()
    assert any(u["qualified_name"] == "unrequired_c" for u in cov_optin["uncovered_symbols"])

    # Dashboard /bindings renders C++ source preview cleanly
    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            register_all_pages(force=True)
            await user.open(f"/bindings/{b_cpp.id}")
            await user.should_see("qwen4_reclaim::build_plan")
            await user.should_see("Read-Only Source Preview")

    asyncio.run(scenario())


def test_c_family_resolver_edge_cases_and_preview_languages(tmp_path: Path):
    from groundcontrol.services.symbol_resolvers import (
        CFamilySymbolResolver,
        _extract_callable_name,
        preview_language_for_path,
    )

    assert preview_language_for_path("mod.py") == "python"
    assert preview_language_for_path("mod.c") == "c"
    assert preview_language_for_path("mod.h") == "c"
    assert preview_language_for_path("mod.cpp") == "cpp"
    assert preview_language_for_path("mod.cu") == "cpp"
    assert preview_language_for_path("README.txt") == "text"

    assert _extract_callable_name("int broken(int x") is None
    assert _extract_callable_name("(grouped)()") is None
    assert _extract_callable_name("int x = compute(1)") is None
    assert _extract_callable_name("if (ready)") is None
    assert _extract_callable_name("plain_var") is None

    resolver = CFamilySymbolResolver()
    sample = r"""
extern "C" {
[[nodiscard]] int arr_sum(int vals[4]) {
    const char *msg = "escaped \"quote\"";
    return vals[0];
}
}
int x = helper(1);
if (cond) { return 0; }
int unclosed_fn(int a) {
    return a;
"""
    syms = resolver.discover(sample, "edge.cpp")
    names = {s["qualified_name"] for s in syms}
    assert "arr_sum" in names
    assert "helper" not in names
    assert "if" not in names

    # Trailing tokens without ';' or '{' exit cleanly
    assert resolver.discover("int dangling_decl", "dangling.c") == []

    # Unsupported extension returns missing binding cleanly
    eng = _make_project(tmp_path)
    eng.create_node(node_id="S009", kind=NodeKind.spec, title="Unsupported ext")
    (tmp_path / "lib.rs").write_text("pub fn main() {}\n", encoding="utf-8")
    b_rs = eng.bindings.register_binding("S009", "lib.rs", "main")
    assert b_rs.status == BindingStatus.missing


def test_web_asset_symbol_resolver_coverage_and_vendor_exclusion(tmp_path: Path):
    from groundcontrol.ir.models import ExclusionKind, ExclusionRule, ExclusionScope
    from groundcontrol.services.symbol_resolvers import (
        WebAssetSymbolResolver,
        preview_language_for_path,
    )

    assert preview_language_for_path("app.js") == "javascript"
    assert preview_language_for_path("theme.css") == "css"
    assert preview_language_for_path("index.html") == "html"

    resolver = WebAssetSymbolResolver()
    empty_syms = resolver.discover("", "src/empty.css")
    assert empty_syms[0]["line_start"] if "line_start" in empty_syms[0] else empty_syms[0]["lineno"] == 1
    assert empty_syms[0]["end_lineno"] == 1
    assert empty_syms[0]["language"] == "css"

    h1 = resolver.fingerprint("body {\n  color: red;\n}\n", empty_syms[0])
    h2 = resolver.fingerprint("body {\ncolor: red;\n}", empty_syms[0])
    h3 = resolver.fingerprint("body {\n  color: blue;\n}\n", empty_syms[0])
    assert h1[0] != h2[0]
    assert h1[1] == h2[1]
    assert h1[1] != h3[1]

    eng = _make_project(tmp_path)
    (tmp_path / "src" / "vendor").mkdir(parents=True, exist_ok=True)
    (tmp_path / "src" / "ui.js").write_text("export const x = 1;\n", encoding="utf-8")
    (tmp_path / "src" / "ui.css").write_text(".x { display: block; }\n", encoding="utf-8")
    (tmp_path / "src" / "ui.html").write_text("<div>ok</div>\n", encoding="utf-8")
    (tmp_path / "src" / "vendor" / "bundle.js").write_text("/* vendor */\n", encoding="utf-8")

    cfg = eng.get_config()
    cfg.required_coverage_paths = ["src"]
    cfg.required_coverage_extensions = [".py", ".js", ".css", ".html"]
    cfg.exclusions.append(
        ExclusionRule(
            id="EXC-001",
            kind=ExclusionKind.path_glob,
            pattern="src/vendor/**",
            applies_to=ExclusionScope.all,
            reason="Third-party vendored bundle",
        )
    )
    eng.repo.save_config(cfg)

    eng.create_node(node_id="S010", kind=NodeKind.spec, title="Web assets")
    for rel in ("src/ui.js", "src/ui.css", "src/ui.html"):
        b = eng.bindings.register_binding("S010", rel, rel, kind="asset")
        assert b.status == BindingStatus.resolved
    cov = eng.bindings.coverage_summary()
    assert cov["coverage_pct"] == 100.0
    assert cov["uncovered_symbols"] == []
    assert cov["excluded_files_count"] == 1



def test_c_attributes_are_not_function_names():
    from groundcontrol.services.symbol_resolvers import CFamilySymbolResolver

    """THM117 conformance: the name is the first one with parentheses that is not an attribute (S082)."""
    source = """
__declspec(dllexport) int exported(int a) { return a; }
extern __declspec(dllimport) int imported(int a);
static __attribute__((noinline, aligned(16))) int hot(void) { return 1; }
__declspec(dllexport) __attribute__((cold)) void both(void) { }
int after(void) __attribute__((unused)) { return 2; }
int plain(int alignas_like) { return 3; }
"""
    found = CFamilySymbolResolver().discover(source, "native/a.c")
    assert [symbol["qualified_name"] for symbol in found] == ["exported", "imported", "hot", "both", "after", "plain"]
    assert [symbol["lineno"] for symbol in found] == [2, 3, 4, 5, 6, 7]
