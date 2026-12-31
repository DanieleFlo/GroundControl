"""Reach the one local process that holds the model, or start it (S073)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from groundcontrol import __version__

SERVER_MODULE = "groundcontrol.services.embedding_server"
_START_SECONDS = 30.0
STARTING = "The local model is starting. Search again in a few seconds."
# A hidden console, own group, below normal priority. Without any console, the interpreter that the
# launcher of a virtual environment starts would open a visible one.
_HIDDEN_WINDOWS = 0x08000000 | 0x00000200 | 0x00004000
_OUTSIDE_JOB = 0x01000000  # Survives the program that started the command.


def state_folder() -> Path:
    """Return the folder of the process state. Every version has its own process."""
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(cache) / "groundcontrol" / "embeddings" / __version__


def address_file() -> Path:
    return state_folder() / "server.json"


def failure_file() -> Path:
    return state_folder() / "failure.txt"


def is_running() -> bool:
    """Tell from its lock whether the process is alive, also after a crash."""
    from filelock import FileLock, Timeout

    if not address_file().is_file():
        return False
    try:
        with FileLock(state_folder() / "server.lock", timeout=0):
            return False
    except Timeout:
        return True


def request(message: dict[str, Any]) -> dict[str, Any] | None:
    """Send one message and return the answer, or None when no process can answer."""
    if not is_running():
        return None
    # Only here: every command loads this module, and few of them ask the model.
    from multiprocessing import AuthenticationError
    from multiprocessing.connection import Client

    try:
        target = json.loads(address_file().read_text(encoding="utf-8"))
        with Client(("127.0.0.1", target["port"]), authkey=bytes.fromhex(target["key"])) as link:
            link.send_bytes(json.dumps(message).encode())
            return json.loads(link.recv_bytes())
    except (OSError, EOFError, ValueError, AuthenticationError):
        return None


def _spawn(arguments: list[str]) -> None:
    command = [sys.executable, "-m", SERVER_MODULE, *arguments]
    folder = state_folder()
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "server.log").open("w", encoding="utf-8") as log:
        streams = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": log, "cwd": folder}
        if sys.platform != "win32":
            subprocess.Popen(command, start_new_session=True, **streams)
            return
        try:
            subprocess.Popen(command, creationflags=_HIDDEN_WINDOWS | _OUTSIDE_JOB, **streams)
        except PermissionError:  # The surrounding program does not let its children leave.
            subprocess.Popen(command, creationflags=_HIDDEN_WINDOWS, **streams)


def start(project_root: Path | None = None) -> None:
    """Ask the process to update the vectors of a project, starting it first if necessary."""
    project = [str(project_root)] if project_root else []
    if project and request({"op": "index", "project": project[0]}) is not None:
        return
    if not is_running():
        _spawn(project)


def request_started(message: dict[str, Any], *, wait: bool) -> dict[str, Any]:
    """Send a message, starting the process if it is not running."""
    if not wait and not is_running():
        start()
        raise ValueError(STARTING)
    start()
    deadline = time.monotonic() + _START_SECONDS
    while (answer := request(message)) is None:
        if time.monotonic() > deadline:
            raise ValueError("The local model did not start in time.")
        time.sleep(0.1)
    return answer
