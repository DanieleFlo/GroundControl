"""Tests for S029 / THM029: `--lean-theorem` validation on `spec formal create` and governed `spec bindings remove`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def _cli(project_root: Path, args: list[str]) -> tuple[int, dict]:
    result = runner.invoke(app, ["--project", str(project_root), *args])
    payload = json.loads(result.stdout) if result.stdout.strip().startswith("{") else {}
    return result.exit_code, payload


def test_formal_create_with_lean_theorem_validation(tmp_path: Path) -> None:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="LeanDxDemo", write_docs=False, write_skills=False)
    eng.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="Sample Spec",
        scope="demo",
        payload={"intent": "Demo"},
    )
    eng.create_node(
        node_id="FM001",
        kind=NodeKind.formal_model,
        title="Core Model",
        scope="demo.formal",
        payload={"path": "formal/Demo.lean", "module": "Demo"},
    )

    lean_file = tmp_path / "formal" / "Demo.lean"
    lean_file.parent.mkdir(parents=True)
    lean_file.write_text(
        "namespace Demo\ntheorem sample_soundness : True := by trivial\nend Demo\n",
        encoding="utf-8",
    )

    # 1. Valid --lean-theorem succeeds and records lean_theorem in payload
    code, payload = _cli(
        tmp_path,
        [
            "formal",
            "create",
            "--id",
            "THM001",
            "--kind",
            "theorem",
            "--title",
            "Sample Soundness",
            "--path",
            "formal/Demo.lean",
            "--module",
            "Demo",
            "--lean-theorem",
            "Demo.sample_soundness",
            "--statement",
            "theorem sample_soundness : True",
            "--formalizes",
            "S001",
            "--depends-on",
            "FM001",
        ],
    )
    assert code == 0
    assert payload["ok"] is True
    assert payload["data"]["node"]["payload"]["lean_theorem"] == "Demo.sample_soundness"

    # 2. --lean-theorem with missing declaration in existing file fails with exit code 2
    bad_thm_code, bad_thm = _cli(
        tmp_path,
        [
            "formal",
            "create",
            "--id",
            "THM002",
            "--kind",
            "theorem",
            "--title",
            "Missing Decl",
            "--path",
            "formal/Demo.lean",
            "--lean-theorem",
            "Demo.does_not_exist",
            "--formalizes",
            "S001",
        ],
    )
    assert bad_thm_code == 2
    assert bad_thm["ok"] is False
    assert "not found" in bad_thm["data"]["message"]

    # 3. --lean-theorem pointing to missing .lean file fails with exit code 2
    bad_file_code, bad_file = _cli(
        tmp_path,
        [
            "formal",
            "create",
            "--id",
            "THM003",
            "--kind",
            "theorem",
            "--title",
            "Missing File",
            "--path",
            "formal/Missing.lean",
            "--lean-theorem",
            "Demo.sample_soundness",
            "--formalizes",
            "S001",
        ],
    )
    assert bad_file_code == 2
    assert bad_file["ok"] is False
    assert "not found" in bad_file["data"]["message"]

    # 4. Direct engine call with invalid kind raises ValueError
    with pytest.raises(ValueError, match="Invalid formal kind"):
        eng.create_formal_artifact(kind="spec", title="Wrong Kind")


def test_bindings_remove_enforces_mutable_approval_required_and_immutable_policies(
    tmp_path: Path,
) -> None:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="BindRemoveDemo", write_docs=False, write_skills=False)
    (tmp_path / "mod.py").write_text(
        "def f_mut():\n    return 1\n\ndef f_prot():\n    return 2\n\ndef f_imm():\n    return 3\n",
        encoding="utf-8",
    )

    eng.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="Mutable Spec",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        payload={"intent": "Mutable"},
    )
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Protected Spec",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Protected"),
        payload={"intent": "Protected"},
    )
    eng.create_node(
        node_id="S003",
        kind=NodeKind.spec,
        title="Immutable Spec",
        policy=PolicyConfig(mode=PolicyMode.immutable, reason="Locked"),
        payload={"intent": "Immutable"},
    )

    b_mut = eng.bindings.register_binding("S001", "mod.py", "mod.f_mut")
    b_prot = eng.bindings.register_binding("S002", "mod.py", "mod.f_prot")
    b_imm = eng.bindings.register_binding("S003", "mod.py", "mod.f_imm")

    # 1. Missing binding returns exit code 1 (NOT_FOUND)
    nf_code, nf_payload = _cli(tmp_path, ["bindings", "remove", "B999"])
    assert nf_code == 1
    assert nf_payload["data"]["error_code"] == "NOT_FOUND"
    with pytest.raises(KeyError):
        eng.execute_binding_remove("B999")

    # 2. Mutable spec binding removed directly (exit code 0)
    mut_code, mut_payload = _cli(tmp_path, ["bindings", "remove", b_mut.id, "--reason", "Cleanup"])
    assert mut_code == 0
    assert mut_payload["data"]["status"] == "removed"
    assert eng.get_binding(b_mut.id) is None

    # 3. Protected spec binding removal queued for HITL approval (exit code 3)
    prot_code, prot_payload = _cli(
        tmp_path, ["bindings", "remove", b_prot.id, "--reason", "Renamed symbol"]
    )
    assert prot_code == 3
    assert prot_payload["data"]["status"] == "pending_approval"
    assert eng.get_binding(b_prot.id) is not None
    approval_id = prot_payload["data"]["approval_id"]

    # Approving executes `binding.remove` and deletes the binding
    app_code, app_payload = _cli(
        tmp_path, ["approvals", "approve", approval_id, "--note", "Looks good"]
    )
    assert app_code == 0
    assert app_payload["data"]["resolution"]["execution_result"]["status"] == "removed"
    assert eng.get_binding(b_prot.id) is None

    # 4. Immutable spec binding removal forbidden (exit code 2)
    imm_code, imm_payload = _cli(tmp_path, ["bindings", "remove", b_imm.id])
    assert imm_code == 2
    assert imm_payload["data"]["error_code"] == "IMMUTABLE_POLICY"
    assert eng.get_binding(b_imm.id) is not None


@pytest.mark.parametrize("command", ["node", "formal"])
@pytest.mark.parametrize("option", ["--parent", "--formalizes", "--depends-on", "--used-by"])
def test_create_saves_nothing_when_a_link_target_is_missing(tmp_path: Path, command: str, option: str) -> None:
    """S066 / THM085: a create command checks every link target before it saves the node."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="LinkDemo", write_docs=False, write_skills=False)
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Spec", payload={"intent": "Demo"})
    before = (eng.list_nodes(), eng.list_edges())

    args = [command, "create", "--id", "THM001", "--kind", "theorem", "--title", "Orphan", "--formalizes", "S001"]
    code, payload = _cli(tmp_path, [*args, option, "S404"])

    assert code == 2
    assert "Node 'S404' not found" in payload["data"]["message"]
    assert (eng.list_nodes(), eng.list_edges()) == before

    code, _ = _cli(tmp_path, args)
    assert code == 0
