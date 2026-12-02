"""The webapp's own Codex home, one per project: a `config.toml` built from
an allowlist of the person's keys and the fixed policy keys, and the
person's login linked in. Nothing else of the person's home reaches it:
no command rules, hooks, MCP servers or profiles."""

import contextlib
import datetime
import hashlib
import json
import math
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.refusals import UsageRefused
from chitragupta.webapp.agent import _auth_link

DIRECTORY = "chitragupta-webapp"
COPIED = (
    "model",
    "model_provider",
    "model_providers",
    "model_reasoning_effort",
    "model_reasoning_summary",
    "model_verbosity",
    "model_context_window",
    "service_tier",
    "forced_login_method",
    "cli_auth_credentials_store",
)
# The adapter checks every one through `config/read`. `approval_policy` is
# not here: Codex 0.173.0 refuses to start with it in `config.toml`, so it
# goes on `thread/start` and `thread/resume`.
FIXED: dict[str, object] = {
    "approvals_reviewer": "user",
    "sandbox_mode": "danger-full-access",
    "web_search": "disabled",
    "check_for_update_on_startup": False,
    "shell_environment_policy": {"inherit": "all"},
    "features": {
        "view_image": False,
        "multi_agent_v2": False,
        "remote_plugin": False,
        "goals": False,
        # Default-on extras the webapp does not need (0.173.0's
        # `codex features list`): tools, browsers, plugins, model review of
        # approvals, MCP sign-ins, a background daemon and `sleep`.
        "apps": False,
        "image_generation": False,
        "browser_use": False,
        "browser_use_external": False,
        "browser_use_full_cdp_access": False,
        "browser_annotation_api": False,
        "computer_use": False,
        "in_app_browser": False,
        "in_app_local_automation": False,
        "plugins": False,
        "plugin_sharing": False,
        "skill_mcp_dependency_install": False,
        "tool_suggest": False,
        "guardian_approval": False,
        "auth_elicitation": False,
        "daemon_auto_start": False,
        "daemon_updates": False,
        "sleep_tool": False,
    },
}

UNREADABLE = "could not read the Codex config {path}: {why}"
UNWRITABLE = "could not write the webapp's Codex config: {why}"


@dataclass(frozen=True)
class Home:
    path: Path
    person: Path


def person_home() -> Path:
    named = os.environ.get("CODEX_HOME")
    return Path(named) if named else Path.home() / ".codex"


def home_path(root: Path, person: Path) -> Path:
    digest = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()
    return person / DIRECTORY / digest[:16]


def _read_person(person: Path) -> dict:
    path = person / "config.toml"
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise UsageRefused(UNREADABLE.format(path=path, why=exc)) from None


def _mapping(value: object) -> Mapping:
    return value if isinstance(value, Mapping) else {}


# Only an exact match of real paths, folded only where the OS folds case,
# so no other spelling of a folder lends this root its decision.
def _same(key: str, wanted: Path) -> bool:
    with contextlib.suppress(OSError, ValueError, TypeError):
        return os.path.normcase(os.path.realpath(key)) == os.path.normcase(str(wanted))
    return False


def repository(root: Path) -> Path | None:
    """The repository holding `root`: Codex keys a project's trust by it."""
    root = root.resolve()
    return next((folder for folder in (root, *root.parents) if (folder / ".git").exists()), None)


# Codex 0.173.0 trusts an undecided project at its first full-access thread
# and loads its `.codex/` layer (CX11): every key Codex may look up gets a
# value, "untrusted" unless the person decided that very folder.
def _decision(projects: Mapping, path: Path) -> str:
    levels = {
        _mapping(table).get("trust_level")
        for key, table in projects.items()
        if "trust_level" in _mapping(table) and _same(key, path)
    }
    return "trusted" if levels == {"trusted"} else "untrusted"


def _trust(projects: Mapping, root: Path) -> dict:
    keys = dict.fromkeys(path for path in (root, repository(root)) if path is not None)
    return {str(path): {"trust_level": _decision(projects, path)} for path in keys}


def config(person: Mapping, root: Path) -> dict:
    """The webapp home's `config.toml`, as a TOML document's table."""
    profile = _mapping(_mapping(person.get("profiles")).get(person.get("profile")))
    found: dict[str, object] = {}
    for key in COPIED:
        for source in (person, profile):
            if key in source:
                found[key] = source[key]
    root = root.resolve()
    projects = _trust(_mapping(person.get("projects")), root)
    prefix = f"{root / '.codex' / 'hooks.json'}:"
    state = {
        key: {"trusted_hash": table["trusted_hash"]}
        for key, table in _mapping(_mapping(person.get("hooks")).get("state")).items()
        if key.startswith(prefix) and "trusted_hash" in _mapping(table)
    }
    found |= {"projects": projects}
    found |= {"hooks": {"state": state}} if state else {}
    return found | FIXED


def _string(text: str) -> str:
    return json.dumps(text, ensure_ascii=False).replace("\x7f", "\\u007f")


def _value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return _string(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return "nan" if math.isnan(value) else repr(value)
    if isinstance(value, datetime.date | datetime.time):
        return value.isoformat()
    if isinstance(value, list):
        return "[" + ", ".join(_value(item) for item in value) + "]"
    if isinstance(value, Mapping):
        pairs = (f"{_string(str(k))} = {_value(v)}" for k, v in value.items())
        return "{ " + ", ".join(pairs) + " }"
    raise UsageRefused(UNWRITABLE.format(why=f"a value of type {type(value).__name__}"))


def dumps(table: Mapping) -> str:
    return "".join(f"{_string(str(key))} = {_value(value)}\n" for key, value in table.items())


def settle(home: Home) -> str | None:
    """Copies a changed copy of the login back, unless the person's changed
    too since it was copied in; then keeps the person's and warns."""
    return _auth_link.settle(home.path, home.person, "Codex")


def prepare(root: Path) -> Home:
    """Makes the home `0700`, rewrites its `config.toml` whole and links the
    person's login; raises `UsageRefused` when the person's config is bad."""
    person = person_home()
    home = Home(home_path(root, person), person)
    table = config(_read_person(person), root)
    text = dumps(table)
    home.path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(home.path, 0o700)
    _auth_link.replace(home.path / "config.toml", text.encode("utf-8"))
    settle(home)
    _auth_link.link(home.path, home.person)
    return home
