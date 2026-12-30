"""Opt-in local previews. Only the dashboard operator supplies process arguments."""

import atexit
import json
import os
import socket
import subprocess
import threading
import time
from urllib.parse import urlsplit

_lock = threading.Lock()
_owned = {}


def _ready(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.2):
            return True
    except OSError:
        return False


def _stop(key):
    proc = _owned.pop(key, None)
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


@atexit.register
def _cleanup():
    for key in list(_owned):
        _stop(key)


def previews(root, action="profiles", name=""):
    """Read trusted profiles from the server environment, never from Todo data."""
    profiles = json.loads(os.getenv("GROUNDCONTROL_PREVIEWS", "{}"))
    with _lock:
        if action == "profiles":
            return [
                dict(
                    name=k,
                    url=v["url"],
                    argv=v["argv"],
                    cwd=v.get("cwd", "."),
                    owned=(root, k) in _owned,
                )
                for k, v in profiles.items()
            ]
        key = root, name
        if action == "stop":
            _stop(key)
            return {}
        profile = profiles[name]
        url = urlsplit(profile["url"])
        cwd = (root / profile.get("cwd", ".")).resolve()
        argv = profile["argv"]
        if (
            url.scheme != "http"
            or url.hostname != "127.0.0.1"
            or not url.port
            or not cwd.is_relative_to(root)
            or not isinstance(argv, list)
            or not argv
        ):
            raise ValueError(
                "Expected project directory, argv array and HTTP loopback URL with port"
            )
        if not _ready(url.port):
            _stop(key)
            _owned[key] = subprocess.Popen(
                argv,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for _ in range(50):
                if _ready(url.port):
                    break
                time.sleep(0.2)
            else:
                _stop(key)
                raise ValueError("Preview failed to start within 10 seconds")
        return {"url": profile["url"], "owned": key in _owned}
