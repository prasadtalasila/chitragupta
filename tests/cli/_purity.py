import builtins
import json
import sqlite3
import subprocess
import time
from pathlib import Path

from chitragupta.core import config

SEALED = (
    (builtins, "open"),
    (Path, "open"),
    (Path, "read_text"),
    (Path, "read_bytes"),
    (sqlite3, "connect"),
    (subprocess, "run"),
    (time, "time"),
)


class Unsealed(BaseException):
    pass


def _refuse(owner, name):
    def refused(*_args, **_kwargs):
        raise Unsealed(f"render_text called {getattr(owner, '__name__', owner)}.{name}")

    return refused


def _config_paths():
    return [
        name
        for name in dir(config)
        if name.endswith(("_PATH", "_DIR")) and isinstance(getattr(config, name), Path)
    ]


def render_sealed(render_text, payload, empty, monkeypatch):
    with monkeypatch.context() as patch:
        patch.chdir(empty)
        for name in _config_paths():
            patch.setattr(config, name, empty)
        for owner, name in SEALED:
            patch.setattr(owner, name, _refuse(owner, name))
        return render_text(payload)


def assert_renders_from_its_payload(render_text, payload, tmp_path, monkeypatch):
    empty = tmp_path / "sealed"
    empty.mkdir()
    round_tripped = json.loads(json.dumps(payload))
    from_json = render_sealed(render_text, round_tripped, empty, monkeypatch)
    from_payload = render_sealed(render_text, payload, empty, monkeypatch)
    assert from_json == from_payload
