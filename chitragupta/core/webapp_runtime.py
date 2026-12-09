"""The webapp's private runtime folder, per user and outside the project
(#1339): `server.json`, its lock, `open.html`, which holds the bearer
token, and `security.jsonl`, the approval log (#1435). Nothing private
stays under `content/`.

`$XDG_STATE_HOME/chitragupta/<hash>/` when that variable is an absolute
path, else `~/.local/state/chitragupta/<hash>/`; on Windows,
`%LOCALAPPDATA%\\chitragupta\\<hash>\\`. `<hash>` is the first 16 hex
digits of the SHA-256 of the project's resolved root, case-folded where
the file system folds case, so one project always finds its own server.
"""

import hashlib
import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from chitragupta.core import envelope, results, runlock
from chitragupta.core.policy import guard
from chitragupta.core.refusals import OutsideProject, Refusal

STATE = "chitragupta"
OPEN_FILE = "open.html"
SERVER_FILE = "server.json"
LOCK_FILE = "server.lock"
# `runlock.pipeline_lock` writes its holder's details beside the lock.
HOLDER_FILE = LOCK_FILE + ".holder"
SECURITY_LOG = "security.jsonl"
FILES = (SERVER_FILE, LOCK_FILE, HOLDER_FILE, OPEN_FILE, SECURITY_LOG)
HASH_DIGITS = 16
OUTSIDE = "not inside a chitragupta project (no config.toml); run 'chitragupta init'"


def state_root(environ: Mapping[str, str] | None = None, platform: str = sys.platform) -> Path:
    """The per-user folder that holds every project's runtime folder."""
    env = os.environ if environ is None else environ
    named = env.get("XDG_STATE_HOME", "")
    if named and Path(named).is_absolute():
        return Path(named) / STATE
    if platform == "win32":
        local = env.get("LOCALAPPDATA", "")
        base = Path(local) if local else Path.home() / "AppData" / "Local"
        return base / STATE
    return Path.home() / ".local" / "state" / STATE


def project_hash(root: Path) -> str:
    key = os.path.normcase(str(root.resolve()))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:HASH_DIGITS]


def folder(root: Path, environ: Mapping[str, str] | None = None) -> Path:
    """`root`'s runtime folder; only the server creates it."""
    return state_root(environ) / project_hash(root)


class RuntimeFile(TypedDict):
    name: str
    path: str
    exists: bool


class Server(TypedDict):
    port: int
    pid: int


def read_server(found: Path) -> Server | None:
    """`server.json` in the runtime folder `found`, or None when missing or
    not a port and pid."""
    try:
        data = json.loads((found / SERVER_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    port, pid = data.get("port"), data.get("pid")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (port, pid)):
        return None
    return Server(port=port, pid=pid)


def alive(pid: int, platform: str = sys.platform) -> bool:
    # On Windows `os.kill` ends the process whatever the signal, so there
    # the held lock, which the system frees when its holder dies, decides.
    if platform == "win32":
        return True
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def serving(found: Path) -> Server | None:
    server = read_server(found)
    if server is None or not alive(server["pid"]):
        return None
    return server if runlock.held(found / LOCK_FILE) else None


class WebappPayload(envelope.Envelope, results.Noted):
    """The webapp's private runtime folder for this project, each file the
    server keeps in it while it runs, and whether one runs now: its
    `server.json` names a live process and the lock is held. The URL never
    carries the token."""

    project: str
    folder: str
    files: list[RuntimeFile]
    running: bool
    port: int | None
    url: str | None


# `webapp --json` reports and exits; without `--json` it serves, so it is
# outside `results.REGISTRY` and builds its envelope here.
VERB = "webapp"
COMMAND = "python -m chitragupta webapp --json"


def paths(root: Path | None) -> WebappPayload:
    """`root` is the project the CLI runs in; None outside one."""
    env = envelope.envelope(VERB, COMMAND)
    try:
        guard.refuse_always(VERB)
        if root is None:
            raise OutsideProject(OUTSIDE, exit_code=2)
    except Refusal as exc:
        exc.envelope = env
        raise
    found = folder(root)
    files = [
        RuntimeFile(name=name, path=str(found / name), exists=(found / name).is_file())
        for name in FILES
    ]
    server = serving(found)
    port = None if server is None else server["port"]
    return WebappPayload(
        **env,
        project=str(root),
        folder=str(found),
        files=files,
        running=server is not None,
        port=port,
        url=None if port is None else f"http://127.0.0.1:{port}/",
        notes=[],
    )
