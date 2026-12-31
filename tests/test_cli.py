"""CLI smoke and end-to-end tests for GroundControl (`spec`)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from typer.testing import CliRunner

from groundcontrol import __version__
from groundcontrol.cli.app import app

runner = CliRunner()


def test_version_command_outputs_valid_json() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload == {
        "schema_version": 1,
        "command": "version",
        "ok": True,
        "data": {"package": "groundcontrol", "version": __version__},
    }


def test_cli_init_create_search_and_approval_flow(tmp_path: Path) -> None:
    p = str(tmp_path)

    res_init = runner.invoke(app, ["-p", p, "init", "--name", "Wallet"])
    assert res_init.exit_code == 0
    assert json.loads(res_init.stdout)["data"]["project_name"] == "Wallet"

    res_guide = runner.invoke(app, ["-p", p, "guide"])
    assert res_guide.exit_code == 0
    assert json.loads(res_guide.stdout)["data"]["project"] == "Wallet"

    res_create = runner.invoke(
        app,
        [
            "-p",
            p,
            "node",
            "create",
            "--id",
            "S001",
            "--kind",
            "contract",
            "--title",
            "Transfer Funds",
            "--scope",
            "wallet.transfer",
            "--policy",
            "approval_required",
            "--intent",
            "Transfer funds between distinct accounts.",
            "--req",
            "REQ-01|event_driven|When transfer is requested, the system SHALL validate balance.",
            "--scenario",
            "Valid transfer|Given sufficient balance|When transfer executes|Then balances update",
        ],
    )
    assert res_create.exit_code == 0

    res_search = runner.invoke(app, ["-p", p, "search", "Transfer"])
    assert res_search.exit_code == 0
    assert json.loads(res_search.stdout)["data"]["count"] >= 1

    # Update protected spec -> queued as pending_approval
    res_upd = runner.invoke(
        app,
        [
            "-p",
            p,
            "node",
            "update",
            "S001",
            "--title",
            "Transfer Funds v2",
            "--rationale",
            "Clarify contract title",
        ],
    )
    assert res_upd.exit_code == 3
    upd_data = json.loads(res_upd.stdout)["data"]
    assert upd_data["status"] == "pending_approval"
    apr_id = upd_data["approval_id"]

    # Approve -> updates node
    res_apr = runner.invoke(app, ["-p", p, "approvals", "approve", apr_id, "--note", "Approved"])
    assert res_apr.exit_code == 0
    assert json.loads(res_apr.stdout)["data"]["status"] == "approved"

    res_get = runner.invoke(app, ["-p", p, "get", "S001"])
    assert res_get.exit_code == 0
    assert json.loads(res_get.stdout)["data"]["node"]["title"] == "Transfer Funds v2"


def test_main_disables_click_windows_expand_args(monkeypatch) -> None:
    from groundcontrol.cli import app as cli_app_mod

    captured: dict[str, object] = {}
    monkeypatch.setattr(cli_app_mod, "app", lambda **kwargs: captured.update(kwargs))
    cli_app_mod.main()
    assert captured == {"windows_expand_args": False}


def test_starting_a_command_loads_no_network_client():
    """Every command pays for what the CLI imports. These modules took a tenth of its start."""
    slow = {"http.client", "urllib.request", "multiprocessing", "ssl", "nicegui"}
    code = "import sys, groundcontrol.cli.app; print(*sys.modules)"
    loaded = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert not slow & set(loaded.split())
