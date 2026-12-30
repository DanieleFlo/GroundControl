"""Tests for standardized SDD specification schema (`S027`, `THM027`), CLI enforcement, UI & Wiki."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from nicegui.testing import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app as cli_app
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import (
    EdgeType,
    NodeKind,
    NodeStatus,
    PolicyConfig,
    PolicyMode,
    RunRecord,
)
from groundcontrol.ir.spec_schema import (
    SPEC_SCHEMA_VERSION,
    audit_node_payload,
    get_spec_schema_info,
    parse_cli_requirement,
    parse_cli_scenario,
    validate_node_payload,
)
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def _valid_spec_payload() -> dict:
    return {
        "spec_schema": SPEC_SCHEMA_VERSION,
        "intent": "Ensure every transfer preserves total balance across accounts.",
        "requirements": [
            {
                "id": "REQ-01",
                "pattern": "event_driven",
                "statement": "When a transfer is requested, the ledger SHALL verify sufficient balance.",
            }
        ],
        "scenarios": [
            {
                "name": "Reject overdraft",
                "given": "Source account has balance 10",
                "when": "A transfer of 25 is requested",
                "then": "The system rejects the transfer with INSUFFICIENT_FUNDS",
                "and_also": ["Both balances remain unchanged"],
            }
        ],
        "assumptions": ["All amounts are exact integer cents."],
        "out_of_scope": ["Multi-currency exchange rates."],
    }


def test_typed_sdd_schema_validation_and_draft_relaxation() -> None:
    """Validate SDD v1 payloads across all node kinds, RFC 2119 enforcement, and draft relaxation (`THM027`)."""
    # 1. Valid spec payload normalizes cleanly
    norm = validate_node_payload(NodeKind.spec, _valid_spec_payload(), status=NodeStatus.active)
    assert norm["spec_schema"] == SPEC_SCHEMA_VERSION
    assert audit_node_payload(NodeKind.spec, norm) == []

    # 2. Contract, invariant, constraint, decision, formal_model, theorem payloads
    contract = validate_node_payload(
        NodeKind.contract,
        {
            **_valid_spec_payload(),
            "inputs": ["amount: int"],
            "outputs": ["receipt_id: str"],
            "preconditions": ["amount > 0"],
            "postconditions": ["sum of balances unchanged"],
            "errors": ["INSUFFICIENT_FUNDS"],
        },
    )
    assert contract["errors"] == ["INSUFFICIENT_FUNDS"]

    inv = validate_node_payload(
        NodeKind.invariant,
        {**_valid_spec_payload(), "property": "sum(balances_after) == sum(balances_before)", "domain": "ledger"},
    )
    assert inv["domain"] == "ledger"

    con = validate_node_payload(
        NodeKind.constraint,
        {**_valid_spec_payload(), "rule": "All identifiers MUST be ASCII English.", "rationale": "Uniformity"},
    )
    assert con["rationale"] == "Uniformity"

    dec = validate_node_payload(
        NodeKind.decision,
        {
            "spec_schema": SPEC_SCHEMA_VERSION,
            "intent": "Use SQLite FTS5 for local search.",
            "context": "Local-first architecture.",
            "decision": "Store search index in SQLite FTS5.",
            "consequences": ["Zero external server required."],
        },
    )
    assert dec["decision"].startswith("Store")

    # 3. Missing intent, missing RFC 2119 keyword, missing scenarios, unknown extra keys fail with E101
    with pytest.raises(ValueError, match="E101 INVALID_SCHEMA"):
        validate_node_payload(NodeKind.spec, {"intent": "Only intent"})

    bad_req = _valid_spec_payload()
    bad_req["requirements"] = [{"id": "REQ-01", "pattern": "ubiquitous", "statement": "The system tries to work."}]
    with pytest.raises(ValueError, match="RFC 2119"):
        validate_node_payload(NodeKind.spec, bad_req)

    bad_extra = {**_valid_spec_payload(), "unexpected_key": 123}
    with pytest.raises(ValueError, match="E101 INVALID_SCHEMA"):
        validate_node_payload(NodeKind.spec, bad_extra)

    with pytest.raises(ValueError, match="E101 INVALID_SCHEMA"):
        validate_node_payload(NodeKind.invariant, _valid_spec_payload())  # missing `property`

    with pytest.raises(ValueError, match="E101 INVALID_SCHEMA"):
        validate_node_payload(NodeKind.constraint, _valid_spec_payload())  # missing `rule`

    # 4. Draft status permits incomplete payloads (`THM027`), non-spec kinds pass through, whitespace checks fail
    draft = validate_node_payload(NodeKind.spec, {"intent": "WIP draft"}, status=NodeStatus.draft)
    assert draft["intent"] == "WIP draft"
    assert validate_node_payload(NodeKind.project, {"intent": "Root"}) == {"intent": "Root"}
    assert audit_node_payload(NodeKind.project, {}) == []
    assert audit_node_payload(NodeKind.spec, {})

    for bad_kind, bad_payload in (
        (NodeKind.spec, {**_valid_spec_payload(), "intent": "   "}),
        (NodeKind.spec, {**_valid_spec_payload(), "requirements": [{"id": "  ", "pattern": "ubiquitous", "statement": "The system SHALL work."}]}),
        (NodeKind.spec, {**_valid_spec_payload(), "scenarios": [{"name": "S", "given": "  ", "when": "w", "then": "t"}]}),
        (NodeKind.invariant, {**_valid_spec_payload(), "property": "   "}),
        (NodeKind.constraint, {**_valid_spec_payload(), "rule": "   "}),
    ):
        with pytest.raises(ValueError, match="E101 INVALID_SCHEMA"):
            validate_node_payload(bad_kind, bad_payload)

    with pytest.raises(ValueError, match="Invalid --req"):
        parse_cli_requirement("no_pipe_separator")
    with pytest.raises(ValueError, match="Invalid --scenario"):
        parse_cli_scenario("Only|Two|Parts")

    # 5. Schema info / template helper
    info = get_spec_schema_info(NodeKind.contract)
    assert info["spec_schema"] == SPEC_SCHEMA_VERSION
    assert "template" in info and "json_schema" in info
    all_info = get_spec_schema_info()
    assert "contract" in all_info["kinds"]


def test_cli_enforces_sdd_schema_on_create_update_and_exposes_spec_schema(tmp_path: Path) -> None:
    """CLI `spec schema`, `spec node create`, and `spec node update` strictly enforce SDD v1 on active specs."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="SchemaCli")
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")

    # 1. `spec schema` returns schema & templates (both `--kind contract` and `--kind sdd`)
    sch = runner.invoke(cli_app, ["--project", str(tmp_path), "schema", "--kind", "contract"])
    assert sch.exit_code == 0
    sch_data = json.loads(sch.stdout)["data"]
    assert sch_data["spec_schema"] == SPEC_SCHEMA_VERSION
    assert "requirements" in sch_data["template"]
    assert runner.invoke(cli_app, ["--project", str(tmp_path), "schema", "--kind", "sdd"]).exit_code == 0
    assert eng.get_spec_schema(NodeKind.spec)["kind"] == "spec"

    # 2. `spec node create` rejects active spec without valid SDD schema (exit code 2)
    bad = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "create",
            "--kind",
            "spec",
            "--title",
            "Unstructured Spec",
            "--parent",
            "PRJ001",
            "--payload",
            '{"intent":"Missing requirements and scenarios"}',
        ],
    )
    assert bad.exit_code == 2
    assert "INVALID_SCHEMA" in bad.stdout

    # 3. `spec node create` allows incomplete draft spec when `--status draft`
    draft_res = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "create",
            "--kind",
            "spec",
            "--title",
            "Draft Spec",
            "--status",
            "draft",
            "--parent",
            "PRJ001",
            "--intent",
            "Early idea",
        ],
    )
    assert draft_res.exit_code == 0

    # 4. `spec node create` succeeds using structured SDD CLI flags
    ok = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "create",
            "--id",
            "S010",
            "--kind",
            "contract",
            "--title",
            "Wallet Transfer",
            "--parent",
            "PRJ001",
            "--intent",
            "Transfer funds safely between two accounts.",
            "--req",
            "REQ-01|event_driven|When transfer is invoked, the wallet SHALL reject negative amounts.",
            "--scenario",
            "Negative amount|Given balance 50|When transfer -10|Then wallet raises INVALID_AMOUNT",
            "--input",
            "amount: int",
            "--output",
            "transfer_id: str",
            "--error",
            "INVALID_AMOUNT",
            "--assumption",
            "Amounts use integer cents",
            "--out-of-scope",
            "Currency conversion",
        ],
    )
    assert ok.exit_code == 0
    created_node = eng.get_node("S010")
    assert created_node is not None
    assert created_node.payload["spec_schema"] == SPEC_SCHEMA_VERSION
    assert created_node.payload["requirements"][0]["id"] == "REQ-01"
    assert created_node.payload["scenarios"][0]["name"] == "Negative amount"

    # 4b. CLI supports invariant/constraint flags and rejects malformed `--req`
    inv_res = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "create",
            "--id",
            "S011",
            "--kind",
            "invariant",
            "--title",
            "Conservation Invariant",
            "--parent",
            "PRJ001",
            "--intent",
            "Preserve total funds.",
            "--property",
            "sum(after) == sum(before)",
            "--domain",
            "wallet",
            "--req",
            "REQ-01|The ledger SHALL preserve sum.",
            "--scenario",
            "Conserve|Given total 100|When transfer 20|Then total is 100",
        ],
    )
    assert inv_res.exit_code == 0

    con_res = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "create",
            "--id",
            "S012",
            "--kind",
            "constraint",
            "--title",
            "English Only",
            "--parent",
            "PRJ001",
            "--intent",
            "Keep repo English.",
            "--rule",
            "All code MUST be English.",
            "--rationale-text",
            "Uniformity",
            "--req",
            "REQ-01|All code MUST be English.",
            "--scenario",
            "Check|Given code|When reviewed|Then English only",
        ],
    )
    assert con_res.exit_code == 0

    bad_req_cli = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "create",
            "--title",
            "Malformed Req",
            "--intent",
            "Test",
            "--req",
            "bad_format",
        ],
    )
    assert bad_req_cli.exit_code == 2

    # 5. `spec node update` rejects schema-breaking patch and supports `--replace-payload`
    bad_upd = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "update",
            "S010",
            "--patch",
            '{"payload":{"requirements":[]}}',
        ],
    )
    assert bad_upd.exit_code == 2
    assert "INVALID_SCHEMA" in bad_upd.stdout

    good_upd = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "update",
            "S010",
            "--replace-payload",
            "--patch",
            json.dumps({"payload": {**_valid_spec_payload(), "inputs": ["x: int"]}}),
            "--rationale",
            "Normalize payload",
        ],
    )
    assert good_upd.exit_code == 3
    proposal = json.loads(good_upd.stdout)["data"]
    assert proposal["status"] == "pending_approval"
    assert eng.get_node("S010").payload["inputs"] == ["amount: int"]
    changes = proposal["diff"]["entries"][0]["after"]["requirement_review"]
    assert any("REQ-01" in change["destination_ids"] for change in changes)

    # S053: raw payload object without top-level `payload` key is wrapped automatically
    raw_upd = runner.invoke(
        cli_app,
        [
            "--project",
            str(tmp_path),
            "node",
            "update",
            "S010",
            "--replace-payload",
            "--title",
            "Transfer Funds Wrapped",
            "--scope",
            "billing.wrapped",
            "--patch",
            json.dumps({**_valid_spec_payload(), "inputs": ["wrapped: int"]}),
            "--rationale",
            "Wrap raw payload",
        ],
    )
    assert raw_upd.exit_code == 3
    raw_data = json.loads(raw_upd.stdout)["data"]
    assert raw_data["status"] == "pending_approval"
    raw_after = raw_data["diff"]["entries"][0]["after"]
    assert raw_after["title"] == "Transfer Funds Wrapped"
    assert raw_after["scope"] == "billing.wrapped"
    assert raw_after["payload"]["inputs"] == ["wrapped: int"]
    configure_context(tmp_path, read_only=True)

    async def review_migration():
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            await user.open(f"/approvals/{proposal['approval_id']}")
            await user.should_see("existing obligation")
            await user.should_see("Check that tests still cover the new behavior.")
            await user.should_see("REQ-01")

    asyncio.run(review_migration())
    eng.approvals.approve(proposal["approval_id"], decided_by="human")
    assert eng.get_node("S010").payload["inputs"] == ["x: int"]

    # 6. Wiki compilation and `/specs/S010` render OpenSpec / EARS / Given-When-Then cleanly
    eng.generate_docs(include_agents_md=False)
    wiki_file = next((tmp_path / "docs" / "wiki" / "entities").glob("s010*.md"))
    wiki_doc = wiki_file.read_text(encoding="utf-8")
    assert "## Purpose" not in wiki_doc  # The introduction already states the intent.
    assert "### Requirement: REQ-01" in wiki_doc
    assert "#### Scenario: Reject overdraft" in wiki_doc
    assert "**GIVEN**" in wiki_doc and "**WHEN**" in wiki_doc and "**THEN**" in wiki_doc

    configure_context(tmp_path, read_only=True)

    async def _run_ui() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            await user.open("/specs/S010")
            await user.should_see("Requirements — EARS & RFC 2119")
            await user.should_see("REQ-01")
            await user.should_see("Scenarios — Given / When / Then")
            await user.should_see("Reject overdraft")
            await user.open("/specs/S011")
            await user.should_see("sum(after) == sum(before)")

    asyncio.run(_run_ui())


def test_sdd_v1_suggestion_auto_creation_audit_batch_and_upgraded_specs_ui(
    tmp_path: Path,
) -> None:
    """Verify approved suggestions emit valid SDD v1, audit/compiler catch schema issues, and /specs UI renders all SDD sections."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="SddFullDemo", write_docs=False, write_skills=False)
    eng.create_node(
        node_id="PRJ001",
        kind=NodeKind.project,
        title="SDD Demo Root",
        scope="demo",
        payload={"intent": "Root"},
    )

    # 1. Approving a `spec suggest` automatically creates a 100% SDD v1 compliant spec
    sug = eng.submit_suggestion(
        title="Support batch SDD cleanup",
        problem="Legacy specs had extra keys left behind after migration.",
        proposal="Clean legacy keys automatically during batch apply",
        request_approval=True,
    )
    resolved = eng.approvals.approve(sug["approval_id"], decided_by="human", note="Implement")
    created_id = resolved.resolution.execution_result["created_spec_id"]
    created_node = eng.get_node(created_id)
    assert created_node is not None
    assert created_node.payload["spec_schema"] == SPEC_SCHEMA_VERSION
    assert audit_node_payload(created_node.kind, created_node.payload) == []
    assert created_node.payload["notes"]["source_approval"] == sug["approval_id"]

    # 2. Legacy unstructured spec triggers W101 when require_sdd_schema=False, E101 when True
    eng.create_node(
        node_id="S099",
        kind=NodeKind.spec,
        title="Legacy Unstructured Spec",
        parent_id="PRJ001",
        payload={"intent": "Old flat spec", "legacy_key": "stale"},
    )
    insp_warn = eng.inspect()
    assert any(d["code"] == "W101" and "S099" in d["entity_refs"] for d in insp_warn["diagnostics"])

    cfg = eng.get_config()
    cfg.require_sdd_schema = True
    eng.repo.save_config(cfg)
    insp_err = eng.inspect()
    assert insp_err["checks"]["structure"] == "failed"
    assert any(d["code"] == "E101" and "S099" in d["entity_refs"] for d in insp_err["diagnostics"])
    aud_err = eng.audit()
    assert aud_err["ok"] is False
    assert any(v["id"] == "S099" for v in aud_err["schema_violations"])

    # 3. `apply_batch` normalizes and replaces legacy keys cleanly via `replace_payload`
    batch_res = eng.specs.apply_batch(
        [
            {
                "op": "node.update",
                "id": "S099",
                "patch": {
                    "payload": {
                        **_valid_spec_payload(),
                        "constraints": ["Must stay deterministic"],
                        "acceptance_criteria": ["Zero legacy keys remain"],
                        "assumptions": ["JSON storage is writable"],
                        "out_of_scope": ["External RPCs"],
                        "notes": {"migrated_from": "legacy"},
                    },
                    "replace_payload": True,
                },
            }
        ],
        rationale="Migrate S099 cleanly",
    )
    assert batch_res["status"] == "applied"
    s099_after = eng.get_node("S099")
    assert s099_after is not None
    assert "legacy_key" not in s099_after.payload
    assert audit_node_payload(s099_after.kind, s099_after.payload) == []

    # 4. Add a compliant ADR decision, a non-compliant spec, and a linked Lean theorem for rich UI rendering
    eng.create_node(
        node_id="DEC001",
        kind=NodeKind.decision,
        title="Use Canonical SDD v1",
        parent_id="PRJ001",
        payload={
            "spec_schema": SPEC_SCHEMA_VERSION,
            "intent": "Standardize architectural records",
            "context": "Unstructured specs drifted",
            "decision": "Enforce SDD v1 across all specs and decisions",
            "alternatives": ["Keep free-form markdown"],
            "consequences": ["Deterministic rendering and automated schema audit"],
        },
    )
    eng.create_node(
        node_id="S100",
        kind=NodeKind.spec,
        title="Broken Legacy Spec",
        parent_id="PRJ001",
        payload={"intent": "Needs migration"},
    )
    eng.create_formal_artifact(
        kind="theorem",
        node_id="THM099",
        title="S099 Proof",
        path="",
        module="Demo",
        statement="theorem s099_ok : True := trivial",
        formalizes=["S099"],
    )

    configure_context(tmp_path, read_only=True)

    async def _run_rich_ui() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)
            # View compliant S099 with Notes, Scope Boundaries, Lean Proof link, and Raw JSON tab
            await user.open("/specs/S099")
            await user.should_see("SDD v1 Valid")
            await user.should_see("Scope Boundaries & Metadata")
            await user.should_see("migrated_from: legacy")
            await user.should_see("Lean Proofs (THM099)")
            await user.should_see("Raw Payload JSON")

            # View compliant ADR DEC001
            await user.open("/specs/DEC001")
            await user.should_see("Contract & Design Clauses")
            await user.should_see("Alternatives Considered")
            await user.should_see("Consequences")

            # View non-compliant S100 with SDD Schema Issues banner
            await user.open("/specs/S100")
            await user.should_see("SDD v1 Schema Issues")

            # Exercise SDD filter dropdown on /specs (compliant & non_compliant)
            await user.open("/specs")
            selects = list(user.find(ui.select).elements)
            schema_sel = next(s for s in selects if "non_compliant" in (s.options or {}))
            with user.client:
                schema_sel.set_value("non_compliant")
            await user.should_see("SDD!")
            with user.client:
                schema_sel.set_value("compliant")
            await user.should_see("SDD")

    from nicegui import ui

    asyncio.run(_run_rich_ui())

    # 5. Verify Windows WinError 10054 event-loop silencer suppresses only 10054 and forwards other errors
    class _DummyLoop:
        def __init__(self) -> None:
            self.forwarded: list[dict] = []

        def default_exception_handler(self, ctx: dict) -> None:
            self.forwarded.append(ctx)

    dummy_loop = _DummyLoop()
    win10054 = ConnectionResetError("reset")
    win10054.winerror = 10054  # type: ignore[attr-defined]
    dash_app._handle_loop_exception(dummy_loop, {"exception": win10054})  # type: ignore[arg-type]
    assert dummy_loop.forwarded == []

    other_err = RuntimeError("real failure")
    dash_app._handle_loop_exception(dummy_loop, {"exception": other_err})  # type: ignore[arg-type]
    assert len(dummy_loop.forwarded) == 1


def test_node_update_rejects_unknown_keys_and_skips_empty_changes(tmp_path: Path) -> None:
    """S060 / THM073: misplaced keys fail, and an update without differences adds no revision."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Patches", write_docs=False, write_skills=False)
    eng.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="Protected",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
    )
    before = eng.repo.get_node("S001")
    misplaced = {"requirements": [], "title": "New"}
    with pytest.raises(ValueError, match="requirements.*Accepted keys.*payload"):
        eng.update_node("S001", misplaced, dry_run=True)
    with pytest.raises(ValueError, match="requirements"):
        eng.specs.apply_batch([{"op": "node.update", "id": "S001", "patch": misplaced}])

    def update(*args: str):
        return runner.invoke(cli_app, ["-p", str(tmp_path), "node", "update", "S001", *args])

    rejected = update("--patch", json.dumps(misplaced))
    assert rejected.exit_code == 2
    assert "INVALID_SCHEMA" in rejected.output

    preview = json.loads(update("--title", "Protected", "--dry-run").stdout)["data"]
    assert preview["requires_approval"] is False
    unchanged = update("--title", "Protected")
    assert unchanged.exit_code == 0
    data = json.loads(unchanged.stdout)["data"]
    assert (data["status"], data["revision"]) == ("unchanged", 1)
    assert eng.repo.get_node("S001") == before
    assert eng.approvals.list_requests(entity_id="S001") == []
    assert update("--title", "Renamed").exit_code == 3


def test_formal_artifacts_get_their_own_ids(tmp_path):
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shop")
    kinds = (NodeKind.formal_model, NodeKind.theorem)
    ids = [engine.create_node(kind=kind, title="New", status=NodeStatus.draft)["node"]["id"] for kind in kinds]
    assert ids == ["FM001", "THM001"]


def test_an_agent_deletes_only_its_new_and_unprotecting_nodes(tmp_path):
    """S074: everything else still waits for the user."""
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shop")

    def deleted(node_id, **node):
        engine.create_node(node_id=node_id, kind=NodeKind.spec, title=node_id, **node)
        engine.create_node(node_id=f"{node_id}9", kind=NodeKind.spec, title="Depends on it")
        engine.add_edge(source=f"{node_id}9", target=node_id, edge_type=EdgeType.depends_on)
        if node_id == "S004":
            engine.create_node(node_id="S0041", kind=NodeKind.spec, title="Child", parent_id=node_id)
        return engine.delete_node(node_id)["status"] == "deleted"

    assert not deleted("S001")  # Nothing is verified yet.
    engine.repo.save_run(RunRecord(id="R001", snapshot="a", ok=True))
    assert deleted("S002")
    assert not deleted("S003", policy=PolicyConfig(mode=PolicyMode.approval_required))
    assert not deleted("S004")
    assert not deleted("S005", provenance="approval:APR-001")
    engine.repo.save_run(RunRecord(id="R002", snapshot="b", ok=False))
    assert deleted("S006")
    assert engine.delete_node("S001")["status"] == "pending_approval"
