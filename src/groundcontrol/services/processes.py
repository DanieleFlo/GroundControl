"""Runs the programs of a project, such as its tests and Lean, and collects their output."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Sequence
from tempfile import TemporaryFile
from typing import IO


def stop_tree(proc: subprocess.Popen) -> None:
    """Stop a process and its children, such as the pytest that `uv run` started."""
    if hasattr(os, "killpg"):
        os.killpg(proc.pid, 9)
    else:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)
    proc.kill()


def _read_output(file: IO[bytes]) -> str:
    file.seek(0)
    return file.read().decode("utf-8", errors="replace").replace("\r\n", "\n")


def join_output(stdout: str | None, stderr: str | None) -> str:
    return (stdout or "") + ("\n" + stderr if stderr else "")


def run_captured(cmd: Sequence[str], *, cwd: str, timeout: float) -> subprocess.CompletedProcess[str]:
    """Run a command and return its output as UTF-8 text, whatever the console code page is.

    Files collect the output because a pipe stays open until every grandchild has exited.
    When the time is over, the raised error carries what was printed until then.
    """
    with TemporaryFile() as out, TemporaryFile() as err:
        with subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=err, start_new_session=True) as proc:
            try:
                code = proc.wait(timeout)
            except BaseException as exc:
                stop_tree(proc)
                if isinstance(exc, subprocess.TimeoutExpired):
                    exc.stdout, exc.stderr = _read_output(out), _read_output(err)
                raise
        return subprocess.CompletedProcess(cmd, code, _read_output(out), _read_output(err))
