"""The webapp's own OpenCode home, one for every project: a config built from an allowlist of the
person's keys and the fixed policy keys, the webapp's plugin, and the person's login linked in. No
permission rule, MCP server, plugin or instruction of the person's may reach it.
"""

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.agent_layout import WEBAPP_OPENCODE, person_config, person_data
from chitragupta.webapp.agent import _auth_link, _opencode_plugin_files

DIRECTORY = WEBAPP_OPENCODE
PERSON_FILES = ("config.json", "opencode.json", "opencode.jsonc")
COPIED = ("model", "small_model", "provider", "enabled_providers", "disabled_providers")
# The adapter checks `share`, `autoupdate`, `snapshot` and `permission["*"]`
# in `GET /config` before it sends a prompt.
FIXED: dict[str, object] = {
    "permission": {"*": "ask", "webfetch": "deny", "websearch": "deny", "question": "deny"},
    "share": "disabled",
    "autoshare": False,
    "autoupdate": False,
    "snapshot": False,
    "formatter": False,
    "lsp": False,
    "mcp": {},
    "instructions": [],
}
PLUGIN = "chitragupta-webapp.js"
XDG = {"XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data", "XDG_STATE_HOME": "state"}
# The person's own config, by file or inline, must not reach the server.
DROPPED_PREFIX = "OPENCODE_"

UNREADABLE = "chitragupta webapp: did not read your OpenCode config {path}: {why}"


@dataclass(frozen=True)
class Home:
    path: Path
    # The person's OpenCode data directory, which holds their login.
    person: Path


def home_path() -> Path:
    return person_data() / DIRECTORY


def data_home(home: Home) -> Path:
    return home.path / XDG["XDG_DATA_HOME"]


def _comment_end(text: str, at: int) -> int:
    if text.startswith("//", at):
        end = text.find("\n", at)
        return len(text) if end < 0 else end
    end = text.find("*/", at + 2)
    return len(text) if end < 0 else end + 2


def _string_end(text: str, at: int) -> int:
    index = at + 1
    while index < len(text) and text[index] != '"':
        index += 2 if text[index] == "\\" else 1
    return index + 1


def strip_jsonc(text: str) -> str:
    kept: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == '"':
            end = _string_end(text, index)
            kept.append(text[index:end])
            index = end
        elif text.startswith(("//", "/*"), index):
            index = _comment_end(text, index)
        elif char in "}]":
            while kept and kept[-1].isspace():
                kept.pop()
            if kept and kept[-1] == ",":
                kept.pop()
            kept.append(char)
            index += 1
        else:
            kept.append(char)
            index += 1
    return "".join(kept)


def _read_file(path: Path) -> dict:
    try:
        found = json.loads(strip_jsonc(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        found = exc
    if not isinstance(found, dict):
        why = found if isinstance(found, Exception) else "not a JSON object"
        sys.stderr.write(UNREADABLE.format(path=path, why=why) + "\n")
        sys.stderr.flush()
        return {}
    return found


def _deep_merged(earlier: dict, later: dict) -> dict:
    merged = dict(earlier)
    for key, value in later.items():
        both = isinstance(value, dict) and isinstance(merged.get(key), dict)
        merged[key] = _deep_merged(merged[key], value) if both else value
    return merged


def read_person(directory: Path) -> dict:
    """Its files are merged in OpenCode's order and OpenCode's way: a mapping key by key, any other
    value replaced by the later file's.
    """
    merged: dict = {}
    for name in PERSON_FILES:
        merged = _deep_merged(merged, _read_file(directory / name))
    return merged


def config(person: Mapping) -> dict:
    return {key: person[key] for key in COPIED if key in person} | FIXED


def _write_if_changed(path: Path, data: bytes) -> None:
    try:
        if path.read_bytes() == data:
            return
    except OSError:
        pass
    _auth_link.replace(path, data)


def _private_dir(path: Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)


def prepare() -> Home:
    """Makes the home `0700`."""
    home = Home(home_path(), person_data())
    for directory in (home.path, *(home.path / name for name in XDG.values())):
        _private_dir(directory)
    configured = home.path / "config" / "opencode"
    (configured / "plugins").mkdir(parents=True, exist_ok=True)
    text = json.dumps(config(read_person(person_config())), indent=2) + "\n"
    _write_if_changed(configured / "opencode.json", text.encode("utf-8"))
    plugin = _opencode_plugin_files.PLUGIN.read_bytes()
    _write_if_changed(configured / "plugins" / PLUGIN, plugin)
    data = home.path / "data" / "opencode"
    data.mkdir(exist_ok=True)
    settle(home)
    _auth_link.link(data, home.person)
    return home


def settle(home: Home) -> str | None:
    return _auth_link.settle(home.path / "data" / "opencode", home.person, "OpenCode")


def serving(home: Home | None) -> Mapping[str, str]:
    return os.environ if home is None else environment(home, os.environ)


def environment(home: Home, base: Mapping[str, str]) -> dict[str, str]:
    """`base` without OpenCode's own variables, with the home's XDG directories."""
    kept = {k: v for k, v in base.items() if not k.upper().startswith(DROPPED_PREFIX)}
    moved = {name: str(home.path / part) for name, part in XDG.items()}
    return {**kept, **moved, "OPENCODE_DISABLE_AUTOUPDATE": "1"}
