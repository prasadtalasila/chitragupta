"""Whether a `codex app-server` runs under the webapp's policy: the home's
fixed keys as `config/read` reports them, the thread's own policy, the
project's command rules and its gate hook. Pure, but for the warning
`warn_unreported` logs and the folders `rules` lists."""

import json
import logging
import os
from collections.abc import Mapping
from pathlib import Path

from chitragupta.webapp.agent import codex_home

log = logging.getLogger("chitragupta.webapp.agent.codex")

THREAD = {
    "approvalPolicy": "untrusted",
    "approvalsReviewer": "user",
    "sandbox": "danger-full-access",
}
SANDBOX = "dangerFullAccess"
# Set by no layer the webapp writes: a trusted project's `.codex/config.toml`
# adds an MCP server here (CX11), so each must be reported and empty.
EMPTY: dict[str, object] = {
    "approval_policy": None,
    "mcp_servers": {},
    "profiles": {},
    "profile": None,
}
RULES = (
    "This project holds Codex command rules ({paths}). Once the project is "
    "trusted, Codex runs a command they allow without asking, so the webapp "
    "will not send it a prompt. Move the rules out of the project to use "
    "Codex in the webapp."
)
GATE_UNTRUSTED = (
    "Codex will not run this project's gate hook until you trust it in Codex; "
    "the webapp still gates the bound draft."
)

UNREPORTED = (
    "Codex did not report these fixed `[features]` keys, so a newer Codex may "
    "have dropped or renamed them: {keys}. The session runs on; check that "
    "Codex has not turned on a feature the webapp turns off under another name."
)


class Refused(Exception):
    pass


def _flat(table: Mapping, prefix: str = "") -> dict[str, object]:
    found: dict[str, object] = {}
    for key, value in table.items():
        if isinstance(value, Mapping):
            found |= _flat(value, f"{prefix}{key}.")
        else:
            found[prefix + key] = value
    return found


def _dug(table: Mapping, dotted: str) -> object:
    for key in dotted.split("."):
        table = table.get(key) if isinstance(table, Mapping) else None
    return table


def _reported(table: Mapping, dotted: str) -> bool:
    for key in dotted.split("."):
        if not isinstance(table, Mapping):
            return True
        if key not in table:
            return False
        table = table[key]
    return True


def unreported(config: Mapping) -> list[str]:
    """Each fixed `[features]` key absent from `config/read`: a warning,
    since a release may drop or rename one. Any other absent key is fatal."""
    features = _flat({"features": codex_home.FIXED["features"]})
    return [key for key in features if not _reported(config, key)]


def warn_unreported(config: Mapping) -> str | None:
    found = unreported(config)
    if not found:
        return None
    message = UNREPORTED.format(keys=", ".join(found))
    log.warning("%s", message)
    return message


def mismatches(config: Mapping, thread: Mapping | None = None) -> list[str]:
    """Each fixed key Codex does not report as written, but for an
    unreported feature, `approval_policy` unset, and the thread's own policy."""
    absent = set(unreported(config))
    missing = [f"{key} is not reported" for key in EMPTY if key not in config]
    wanted = _flat(codex_home.FIXED) | {k: v for k, v in EMPTY.items() if k in config}
    found = [(key, _dug(config, key), value) for key, value in wanted.items() if key not in absent]
    if thread is not None:
        found += [(key, thread.get(key), want) for key, want in THREAD.items() if key != "sandbox"]
        found += [("sandbox", _dug(thread, "sandbox.type"), SANDBOX)]
    return missing + [
        f"{key} is {json.dumps(got)}, not {json.dumps(want)}"
        for key, got, want in found
        if got != want
    ]


def found(read: Mapping, home: Path, thread: Mapping | None = None) -> list[str]:
    return mismatches(read.get("config") or {}, thread) + foreign(read, home)


UNORIGINED = "config/read did not report where its keys come from"


def foreign(read: Mapping, home: Path) -> list[str]:
    """Each key `config/read` reports as set anywhere but the webapp home's
    own `config.toml`: a project's or system layer may set any key, so an
    allowlist of origins, not of keys, is what holds (CX11)."""
    origins = read.get("origins")
    if not isinstance(origins, Mapping) or not origins:
        return [UNORIGINED]
    own = os.path.realpath(home / "config.toml")
    found = []
    for key, origin in origins.items():
        name = _mapping(_mapping(origin).get("name"))
        file = name.get("file")
        if name.get("type") == "user" and isinstance(file, str) and os.path.realpath(file) == own:
            continue
        where = name.get("dotCodexFolder") or file or f"the {name.get('type')} layer"
        found.append(f"{key} comes from {where}")
    return sorted(found)


def _mapping(value: object) -> Mapping:
    return value if isinstance(value, Mapping) else {}


def _holds(folder: Path) -> bool:
    try:
        return any(folder.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True


def rules(root: Path) -> list[Path]:
    """Each `.codex/rules` folder holding anything that Codex reads for a
    trusted project at `root`: the root's, and those up to its repository's
    root (CX11). `config/read` does not report them; unreadable counts."""
    root, top = root.resolve(), codex_home.repository(root)
    chain = [root, *root.parents]
    folders = [folder / ".codex" / "rules" for folder in chain[: chain.index(top or root) + 1]]
    return [folder for folder in folders if _holds(folder)]


def gate_untrusted(listed: Mapping) -> bool:
    hooks = [hook for entry in listed.get("data") or [] for hook in entry.get("hooks") or []]
    return not any(
        hook.get("source") == "project"
        and hook.get("eventName") == "postToolUse"
        and hook.get("enabled", True)
        and hook.get("trustStatus") in ("trusted", "managed")
        for hook in hooks
    )


def check_rules(root: Path) -> None:
    if found := rules(root):
        raise Refused(RULES.format(paths=", ".join(str(path) for path in found)))


def check(found: list[str]) -> None:
    if found:
        raise Refused(
            "Codex is not running under the webapp's settings ("
            + "; ".join(found)
            + "), so the webapp will not send it a prompt. A project's "
            "`.codex/config.toml` can cause this."
        )
