"""Whether a `codex app-server` runs under the webapp's policy: the home's
fixed keys as `config/read` reports them, the thread's own policy, and the
project's gate hook. Pure, but for the warning `warn_unreported` logs."""

import json
import logging
from collections.abc import Mapping

from chitragupta.webapp.agent import codex_home

log = logging.getLogger("chitragupta.webapp.agent.codex")

THREAD = {
    "approvalPolicy": "untrusted",
    "approvalsReviewer": "user",
    "sandbox": "danger-full-access",
}
SANDBOX = "dangerFullAccess"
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
    wanted = _flat(codex_home.FIXED) | {"approval_policy": None}
    found = [(key, _dug(config, key), value) for key, value in wanted.items() if key not in absent]
    if thread is not None:
        found += [(key, thread.get(key), want) for key, want in THREAD.items() if key != "sandbox"]
        found += [("sandbox", _dug(thread, "sandbox.type"), SANDBOX)]
    return [
        f"{key} is {json.dumps(got)}, not {json.dumps(want)}"
        for key, got, want in found
        if got != want
    ]


def gate_untrusted(listed: Mapping) -> bool:
    hooks = [hook for entry in listed.get("data") or [] for hook in entry.get("hooks") or []]
    return not any(
        hook.get("source") == "project"
        and hook.get("eventName") == "postToolUse"
        and hook.get("enabled", True)
        and hook.get("trustStatus") in ("trusted", "managed")
        for hook in hooks
    )


def check(found: list[str]) -> None:
    if found:
        raise Refused(
            "Codex is not running under the webapp's settings ("
            + "; ".join(found)
            + "), so the webapp will not send it a prompt. A project's "
            "`.codex/config.toml` can cause this."
        )
