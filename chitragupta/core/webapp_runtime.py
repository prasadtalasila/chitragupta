"""The webapp's private runtime folder, per user and outside the project
(#1339): `server.json`, its lock and `open.html`, which holds the bearer
token. Nothing private stays under `content/`.

`$XDG_STATE_HOME/chitragupta/<hash>/` when that variable is an absolute
path, else `~/.local/state/chitragupta/<hash>/`; on Windows,
`%LOCALAPPDATA%\\chitragupta\\<hash>\\`. `<hash>` is the first 16 hex
digits of the SHA-256 of the project's resolved root, case-folded where
the file system folds case, so one project always finds its own server.
"""

import hashlib
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from chitragupta.core import envelope, results
from chitragupta.core.policy import guard
from chitragupta.core.refusals import OutsideProject, Refusal

STATE = "chitragupta"
OPEN_FILE = "open.html"
SERVER_FILE = "server.json"
LOCK_FILE = "server.lock"
# `runlock.pipeline_lock` writes its holder's details beside the lock.
HOLDER_FILE = LOCK_FILE + ".holder"
FILES = (SERVER_FILE, LOCK_FILE, HOLDER_FILE, OPEN_FILE)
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


class WebappPayload(envelope.Envelope, results.Noted):
    """The webapp's private runtime folder for this project, and each file
    the server keeps in it while it runs."""

    project: str
    folder: str
    files: list[RuntimeFile]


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
    return WebappPayload(**env, project=str(root), folder=str(found), files=files, notes=[])
