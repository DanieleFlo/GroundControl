"""Governed edge removal (S069) and the static scan of Lean files (S068)."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import CheckStatus, EdgeType, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services import lean_project
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.lean_source import lean_code, scan_lean_files


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Policy", write_docs=False, write_skills=False)
    for key, mode in (("ROOT", PolicyMode.immutable), ("MID", PolicyMode.mutable), ("LEAF", PolicyMode.mutable)):
        eng.create_node(node_id=key, kind=NodeKind.domain, title=key, policy=PolicyConfig(mode=mode))
    eng.add_edge(source="MID", target="LEAF", edge_type=EdgeType.parent_of)
    return eng


def cli(eng: GroundControlEngine, *args: str) -> tuple[int, dict]:
    result = CliRunner().invoke(app, ["-p", str(eng.repo.project_root), *args])
    return result.exit_code, json.loads(result.stdout)["data"]


def test_removing_a_protecting_edge_waits_for_approval(engine) -> None:
    edge = engine.add_edge(source="ROOT", target="MID", edge_type=EdgeType.parent_of)["id"]
    code, data = cli(engine, "edge", "remove", edge, "--rationale", "Restructure")
    assert (code, data["status"], sorted(data["relaxed"])) == (3, "pending_approval", ["LEAF", "MID"])
    request = engine.approvals.get_request(data["approval_id"])
    assert request.rationale == "Restructure"
    assert (request.trigger.policy, request.trigger.policy_source) == ("immutable", "ROOT")
    assert {e.entity_id: (e.before, e.after) for e in request.diff.entries} == {
        key: ({"effective_policy": "immutable"}, {"effective_policy": "mutable"}) for key in ("MID", "LEAF")
    }
    assert engine.graph.resolve_effective_policy("LEAF").effective == PolicyMode.immutable
    engine.approvals.approve(request.id)
    assert engine.graph.resolve_effective_policy("LEAF").effective == PolicyMode.mutable


def test_an_edge_that_protects_nothing_is_removed_at_once(engine) -> None:
    edge = engine.add_edge(source="ROOT", target="LEAF", edge_type=EdgeType.depends_on)["id"]
    assert cli(engine, "edge", "remove", edge) == (
        0,
        {"status": "deleted", "operation": "edge.remove", "id": edge, "deleted": True},
    )


def test_approving_the_removal_of_a_missing_edge_is_reported(engine) -> None:
    edge = engine.add_edge(source="ROOT", target="MID", edge_type=EdgeType.parent_of)["id"]
    request = engine.remove_edge(edge)["approval_id"]
    engine.repo.delete_edge(edge)
    with pytest.raises(ApprovalError) as error:
        engine.approvals.approve(request)
    assert error.value.code == "NOT_FOUND"


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("axiom cheat : False\n", ["E303"]),
        ("@[simp] private axiom a.b (n : Nat) : n = n\n", ["E303"]),
        ("theorem t : True := by sorry\n", ["E302"]),
        ("/- sorry /- axiom x -/ sorry -/\ntheorem t : True := trivial -- sorry\n", []),
        ("def s := \"sorry -- \\\" axiom x\"\ndef c := '\"'\ndef t := '\\''\n", []),
        ("def c := '\"'\ntheorem t' : True := by sorry\n", ["E302"]),
        ("def s := s!\"{(sorry : Nat)}\"\n", ["E302"]),
        ("theorem t : False := by admit\n", ["E302"]),
        ("theorem t : 2 = 2 := by native_decide\n", ["E303"]),
        ("-- admit native_decide\ndef admitted := 1\ndef x.admit := \"admit\"\n", []),
        ("#print axioms t\n/- open sorry", []),
    ],
)
def test_lean_scan(engine, source, expected) -> None:
    folder = engine.repo.project_root / "formal"
    folder.mkdir(exist_ok=True)
    (folder / "A.lean").write_text(source, encoding="utf-8")
    assert [d.code for d in scan_lean_files(engine.repo)] == expected
    assert lean_code(source).count("\n") == source.count("\n")
    assert engine.inspect()["checks"]["lean_static"] == ("failed" if expected else "passed")


def test_custom_axiom_fails_only_the_axiom_policy(engine, monkeypatch) -> None:
    folder = engine.repo.project_root / "formal"
    folder.mkdir(exist_ok=True)
    (folder / "lakefile.toml").write_text('name = "x"\n', encoding="utf-8")
    (folder / "A.lean").write_text("-- note\naxiom cheat : False\n", encoding="utf-8")
    read = json.dumps({"modules": {"A": []}, "constants": [], "axioms": []})
    done = lean_project.subprocess.CompletedProcess([], 0, read, "")
    monkeypatch.setattr(lean_project.shutil, "which", lambda _: "lake")
    monkeypatch.setattr(lean_project, "run_captured", lambda *_, **__: done)
    build, proofs, axioms, diagnostics = engine.compiler._check_lean(engine.get_config())
    assert (build, proofs, axioms) == (CheckStatus.passed, CheckStatus.passed, CheckStatus.failed)
    assert [d.message for d in diagnostics] == ["Custom axiom 'cheat' declared in 'formal/A.lean', line 2."]
