"""The named actions a person runs on selected text: three built in, the rest saved for the
project in `content/style/actions.json`, which holds only what differs from the built-in ones.
"""

import json
import unicodedata
from pathlib import Path
from typing import Any, TypedDict

from chitragupta.core import _file_lock, config, results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft import _moved
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Option, Positional
from chitragupta.core.invocation import Invocation
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

ActionId = str

BUILT_IN: dict[str, tuple[str, str]] = {
    "tighten": ("Tighten", "Say the same in fewer words."),
    "clarify": ("Clarify", "Make this clear to this draft's reader, in words they know."),
    "ground": (
        "Add citation",
        "Support this claim with the kept evidence, rewording it only as far as the evidence "
        "needs.",
    ),
}
# What it was called, still taken where a name is.
_ONCE = {"ground it": "ground"}
# A project's own action from before the built-in one took its name.
_TAKEN = "add citation"
MAX_NAME = 24
MAX_INSTRUCTION = 500
MAX_SAVED = 20
VERSION = 1
# Some scripts and emoji are not written without them.
_JOINERS = "\u200c\u200d"
# The authorship journal keeps its own words under this name.
RESERVED = "own"

DAMAGED = "{path} is damaged and cannot be read. Fix or delete it; nothing was changed."
LATER = "{path} was written by a later version of chitragupta. Update chitragupta to read it."
BUSY = "Another change to the actions is under way. Try again in a moment."


class ActionRow(TypedDict):
    id: str
    label: str
    instruction: str
    built_in: bool
    changed: bool


class ActionsPayload(Envelope, results.Noted):
    actions: list[ActionRow]


def lock_path() -> Path:
    return config.ACTIONS_PATH.with_name(".actions.lock")


def _old_lock_path() -> Path:
    return config.OLD_ACTIONS_PATH.with_name(".actions.lock")


def _fold(name: str) -> str:
    return " ".join(name.split()).casefold()


def _sound(held: Any) -> bool:
    return (
        isinstance(held, dict)
        and isinstance(held.get("v"), int)
        and not isinstance(held["v"], bool)
        and isinstance(held.get("actions"), list)
        and all(
            isinstance(each, dict)
            and isinstance(each.get("name"), str)
            and isinstance(each.get("instruction"), str)
            for each in held["actions"]
        )
        and len({_key(_own(each)["name"]) for each in held["actions"]}) == len(held["actions"])
    )


def _own(entry: dict[str, str]) -> dict[str, str]:
    # The file names a changed built-in action by its id, never by its label.
    if _fold(entry["name"]) != _TAKEN:
        return entry
    return {**entry, "name": f"{BUILT_IN['ground'][0]} (mine)"}


def _read(path: Path) -> list[dict[str, str]]:
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        # A change made meanwhile moves the old file.
        return [] if path == config.ACTIONS_PATH else _read(config.ACTIONS_PATH)
    except (OSError, ValueError) as exc:
        raise Conflict(DAMAGED.format(path=path)) from exc
    if isinstance(held, dict) and isinstance(held.get("v"), int) and held["v"] > VERSION:
        raise Conflict(LATER.format(path=path))
    if not _sound(held) or held["v"] != VERSION:
        raise Conflict(DAMAGED.format(path=path))
    return [_own(each) for each in held["actions"]]


def _built_in_id(folded: str) -> str | None:
    for ident, (label, _) in BUILT_IN.items():
        if folded in (ident, label.casefold()):
            return ident
    return _ONCE.get(folded)


def _key(name: str) -> str:
    return _built_in_id(_fold(name)) or _fold(name)


def _rows(stored: list[dict[str, str]]) -> list[ActionRow]:
    changed = {_key(each["name"]): each["instruction"] for each in stored}
    rows = [
        ActionRow(
            id=ident,
            label=label,
            instruction=changed.get(ident, default),
            built_in=True,
            changed=ident in changed,
        )
        for ident, (label, default) in BUILT_IN.items()
    ]
    rows += [
        ActionRow(
            id=" ".join(each["name"].split()),
            label=" ".join(each["name"].split()),
            instruction=each["instruction"],
            built_in=False,
            changed=False,
        )
        for each in stored
        if _built_in_id(_fold(each["name"])) is None
    ]
    return rows


def _write(stored: list[dict[str, str]]) -> None:
    config.ACTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"v": VERSION, "actions": stored}, indent=2, ensure_ascii=False) + "\n"
    write_atomically(config.ACTIONS_PATH, text)


def _place() -> Path:
    return _moved.place(config.ACTIONS_PATH, config.OLD_ACTIONS_PATH)


def _moving(change) -> list[dict[str, str]]:
    """Under the lock an earlier release saves under, or its save meanwhile would be deleted. No
    note asks to move the file: this does.
    """
    with _file_lock.held(_old_lock_path()):
        stored = change(_read(config.OLD_ACTIONS_PATH))
        _write(stored)
        _moved.delete_old(config.ACTIONS_PATH, config.OLD_ACTIONS_PATH)
    return stored


def _changing(change) -> list[dict[str, str]]:
    stored = change(_read(_place()))
    _write(stored)
    return stored


def _locked(change) -> ActionsPayload:
    try:
        with _file_lock.held(lock_path()):
            old_alone = config.OLD_ACTIONS_PATH.exists() and not config.ACTIONS_PATH.exists()
            stored = _moving(change) if old_alone else _changing(change)
            return ActionsPayload(actions=_rows(stored))
    except _file_lock.Busy:
        raise Conflict(BUSY) from None


def _invisible(text: str, allowed: str = "") -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") and c not in allowed for c in text)


def _checked(name: str, instruction: str) -> tuple[str, str]:
    if "\n" in name or "\r" in name:
        raise UsageRefused("An action's name is one line.")
    name, instruction = " ".join(name.split()), instruction.strip()
    if not name or name.casefold() == RESERVED or len(name) > MAX_NAME:
        raise UsageRefused(
            f"An action's name is 1 to {MAX_NAME} characters, and is not `{RESERVED}`. "
            f"It has {len(name)}."
        )
    if not instruction or len(instruction) > MAX_INSTRUCTION:
        raise UsageRefused(
            f"An action's instruction is 1 to {MAX_INSTRUCTION} characters. "
            f"It has {len(instruction)}."
        )
    if _invisible(name) or _invisible(instruction, _JOINERS + "\n\r\t"):
        raise UsageRefused("An action holds a control or invisible character. Type it again.")
    return name, instruction


def _saved_count(stored: list[dict[str, str]]) -> int:
    return len([each for each in stored if _built_in_id(_fold(each["name"])) is None])


@results.command(Invocation("draft actions list"))
def build_actions_list() -> ActionsPayload:
    return ActionsPayload(actions=_rows(_read(_place())))


@results.command(
    Invocation("draft actions save", Positional("name"), Option("instruction", "--instruction"))
)
def build_actions_save(name: str, *, instruction: str) -> ActionsPayload:
    name, instruction = _checked(name, instruction)
    key = _key(name)
    ident = _built_in_id(key)

    def change(stored: list[dict[str, str]]) -> list[dict[str, str]]:
        at = next((i for i, each in enumerate(stored) if _key(each["name"]) == key), None)
        restored = ident is not None and instruction == BUILT_IN[ident][1]
        if ident is None and at is None and _saved_count(stored) >= MAX_SAVED:
            raise UsageRefused(f"A project keeps at most {MAX_SAVED} saved actions.")
        spelled = name if at is None else stored[at]["name"]
        entry = {"name": ident or spelled, "instruction": instruction}
        rest = [each for i, each in enumerate(stored) if i != at]
        if restored:
            return rest
        return [*stored[:at], entry, *stored[at + 1 :]] if at is not None else [*rest, entry]

    return _locked(change)


@results.command(Invocation("draft actions delete", Positional("name")))
def build_actions_delete(name: str) -> ActionsPayload:
    key = _key(name)

    def change(stored: list[dict[str, str]]) -> list[dict[str, str]]:
        kept = [each for each in stored if _key(each["name"]) != key]
        if len(kept) == len(stored):
            raise NotFound(f"There is no saved or changed action called `{name}`.")
        return kept

    return _locked(change)


def action_of(ident: str) -> ActionRow:
    key = _key(ident)
    for row in _rows(_read(_place())):
        if _key(row["id"]) == key:
            return row
    raise NotFound(f"There is no action called `{ident}`.")
