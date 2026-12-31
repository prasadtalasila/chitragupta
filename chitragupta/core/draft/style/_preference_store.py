"""`content/style/preferences.json`: the preferences a person said Yes to, and the proposals they
declined.

`check` reads this file, so nothing here may import it or the counts.
"""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, NotRequired, TypedDict

from chitragupta.core import config
from chitragupta.core.draft import _versioned_json
from chitragupta.core.draft._one_line import is_one_line
from chitragupta.core.draft.style._preference_rules import SILENCEABLE
from chitragupta.core.refusals import Conflict

if TYPE_CHECKING:
    from chitragupta.core.draft.style._preference_counts import Kind
    from chitragupta.core.draft.style.check import StyleFinding

VERSION = 1

DAMAGED = (
    "{path} is damaged and cannot be read. Delete it or restore it from a backup; "
    "nothing was changed."
)
BUSY = "Another change to the preferences is under way. Try again in a moment."


class Unreadable(Conflict, ValueError):
    pass


class Held(TypedDict):
    id: str
    kind: "Kind"
    rule: str
    # Absent for a whole rule.
    match: NotRequired[str]
    # Absent for silence.
    replacement: NotRequired[str]
    date: str
    count: int
    drafts: int


class Declined(TypedDict):
    id: str
    date: str
    count: int


Lists = tuple[list[Held], list[Declined]]

_HELD = {"id": str, "rule": str, "date": str, "count": int, "drafts": int}
_DECLINED = {"id": str, "date": str, "count": int}
# Each one's fewest characters.
_WORDS = {"id": 1, "rule": 1, "match": 1, "replacement": 0}


def _is(value: Any, kind: type) -> bool:
    return isinstance(value, kind) and not isinstance(value, bool)


def _typed(entry: Any, fields: Mapping[str, type]) -> bool:
    return isinstance(entry, dict) and all(_is(entry.get(n), kind) for n, kind in fields.items())


def _bounded(entry: Mapping[str, Any]) -> bool:
    return all(is_one_line(entry[name], least) for name, least in _WORDS.items() if name in entry)


def _sound_declined(entry: Any) -> bool:
    return _typed(entry, _DECLINED) and _bounded(entry)


def _sound_held(entry: Any) -> bool:
    return (
        _typed(entry, _HELD)
        and entry.get("kind") in ("silence", "write")
        and _bounded(entry)
        and (entry["kind"] == "silence" or "match" in entry)
    )


def _sound(found: Any) -> bool:
    return (
        _typed(found, {"v": int, "preferences": list, "declined": list})
        and found["v"] == VERSION
        and all(_sound_held(each) for each in found["preferences"])
        and all(_sound_declined(each) for each in found["declined"])
    )


def read() -> Lists:
    """Any unsound entry refuses the whole file, or the next change would drop a person's choice."""
    path = config.PREFERENCES_PATH
    try:
        found = _versioned_json.read(
            path,
            VERSION,
            _sound,
            damaged=Unreadable(DAMAGED.format(path=path)),
            later=Unreadable(_versioned_json.LATER.format(path=path)),
        )
    except FileNotFoundError:
        return [], []
    return found["preferences"], found["declined"]


def _word(match: str) -> str:
    """Spaces as a dossier's table keeps them, which is where a held match came from."""
    return " ".join(match.split()).casefold()


def _dismissed_only(finding: "StyleFinding") -> "StyleFinding":
    places = [place for place in finding["occurrences"] if "dismissed" in place]
    return {**finding, "occurrences": places, "count": 0, "line": places[0]["line"]}


def silence(findings: "list[StyleFinding]") -> "tuple[list[StyleFinding], int]":
    """The findings to report, and how many live occurrences were left out. Dismissed ones stay, so
    they can be listed and restored. A rule outside `SILENCEABLE` is reported whatever the file
    says.
    """
    held = {
        (each["rule"], _word(each["match"]) if "match" in each else None)
        for each in read()[0]
        if each["kind"] == "silence" and each["rule"] in SILENCEABLE
    }
    shown, silenced = [], 0
    for finding in findings:
        rule = finding["rule"]
        if held.isdisjoint({(rule, None), (rule, _word(finding["match"]))}):
            shown.append(finding)
            continue
        silenced += finding["count"]
        if finding["dismissed"]:
            shown.append(_dismissed_only(finding))
    return shown, silenced


def _lock_path() -> Path:
    return config.PREFERENCES_PATH.with_name(".preferences.lock")


def _write(held: list[Held], declined: list[Declined]) -> None:
    found = {"v": VERSION, "preferences": held, "declined": declined}
    _versioned_json.write(config.PREFERENCES_PATH, found)


def change(fn: Callable[[list[Held], list[Declined]], Lists]) -> None:
    with _versioned_json.locked(_lock_path(), BUSY):
        _write(*fn(*read()))
