"""The files the webapp's OpenCode plugin reads beside a session's scope
file: its settings and the layout its hook reads, both `0600` and written by
the server at session start, and the ready file the plugin writes when it
loads. They hold paths, not secrets; `decide` denies any line naming their
directory."""

import json
import sys
from collections.abc import Mapping
from pathlib import Path

import chitragupta
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent import _opencode_hook
from chitragupta.webapp.agent.scope_files import write_private

PLUGIN = Path(__file__).with_name("opencode_plugin.js")
HOOK = Path(_opencode_hook.__file__)
SETTINGS_SUFFIX = ".opencode-plugin.json"
READY_SUFFIX = ".opencode-plugin.ready"
XDG = ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME")
SUFFIXES = (SETTINGS_SUFFIX, _opencode_hook.LAYOUT_SUFFIX, READY_SUFFIX)


def _beside(scope_file: Path, suffix: str) -> Path:
    return scope_file.with_name(scope_file.name + suffix)


# The XDG values are the server's, restored in the agent's shell; unset is
# the empty string, which the XDG specification reads as unset.
def settings(environ: Mapping[str, str]) -> dict:
    return {
        "python": sys.executable,
        "hook": str(HOOK),
        "pythonpath": str(Path(chitragupta.__file__).resolve().parent.parent),
        "xdg": {name: environ.get(name, "") for name in XDG},
    }


def write(scope_file: Path, layout: Layout, environ: Mapping[str, str]) -> None:
    _beside(scope_file, READY_SUFFIX).unlink(missing_ok=True)
    write_private(_beside(scope_file, SETTINGS_SUFFIX), json.dumps(settings(environ)))
    layout_text = json.dumps(_opencode_hook.layout_document(layout))
    write_private(_beside(scope_file, _opencode_hook.LAYOUT_SUFFIX), layout_text)


def ready(scope_file: Path) -> bool:
    return _beside(scope_file, READY_SUFFIX).is_file()


def remove(scope_file: Path) -> None:
    for suffix in SUFFIXES:
        _beside(scope_file, suffix).unlink(missing_ok=True)
