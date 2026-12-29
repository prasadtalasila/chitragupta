"""`config list`, `get`, `set` and `wizard`, over the list, the checks and the writer."""

import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TypedDict

from chitragupta.core import envelope, results, runlock, webapp_runtime
from chitragupta.core.config_load import NoProjectError
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.project_root import PROJECT_MARKER, SETUP_MARKERS
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import (
    SETTINGS,
    Setting,
    available,
    by_name,
    checks,
    file,
    save,
    values,
)

LIST = Invocation("config list")
GET = Invocation("config get", Positional("name"))
SET = Invocation("config set", Positional("pairs"), Flag("yes", "--yes"))
WIZARD = Invocation("config wizard")


class SettingRow(TypedDict):
    name: str
    table: str
    key: str
    kind: str
    choices: list[str]
    help: str
    default: str
    value: str
    guided: bool
    override: str | None
    # "docling" or "enrich" when this installation lacks what the setting needs.
    requires: str | None


class ConfigListPayload(envelope.Envelope, results.Noted):
    settings: list[SettingRow]
    unknown: list[str]


class ConfigGetPayload(envelope.Envelope, results.Noted):
    setting: SettingRow


class ChangeRow(TypedDict):
    name: str
    old: str
    new: str


class ConfigSavePayload(envelope.Envelope, results.Noted):
    changes: list[ChangeRow]
    warnings: list[str]
    saved: bool


Confirm = Callable[[checks.Review], bool]
# The setting, its value as typed, and why the last answer was refused; "" keeps the value.
Ask = Callable[[Setting, str, str], str]


def row(setting: Setting, current: file.Current) -> SettingRow:
    absent = available.missing()
    need = available.needs(setting)
    return SettingRow(
        name=setting.name,
        table=setting.table,
        key=setting.key,
        kind=setting.kind,
        choices=list(available.choices(setting, absent)),
        help=setting.help,
        default=values.to_text(setting.default),
        value=values.to_text(current.values[setting.name]),
        guided=setting.guided,
        override=setting.env if setting.env in os.environ else None,
        requires=need if need in absent else None,
    )


def change_rows(review: checks.Review) -> list[ChangeRow]:
    return [ChangeRow(name=c.name, old=c.old, new=c.new) for c in review.changes]


def readable(root: Path | None) -> Path:
    if root is None or not any((root / name).is_file() for name in SETUP_MARKERS):
        raise NoProjectError((root or Path.cwd()) / PROJECT_MARKER)
    if "CONFIG_PATH" in os.environ:
        raise Refusal("CONFIG_PATH names another config file; unset it, or edit that file by hand")
    return root


def writable(root: Path | None) -> Path:
    root = readable(root)
    if runlock.held(webapp_runtime.folder(root) / webapp_runtime.LOCK_FILE):
        raise Refusal("the webapp is running in this project; stop it, then run this again")
    return root


@results.command(LIST)
def build_config_list(root: Path | None) -> ConfigListPayload:
    current = file.read(readable(root))
    return ConfigListPayload(
        settings=[row(setting, current) for setting in SETTINGS], unknown=list(current.unknown)
    )


@results.command(GET)
def build_config_get(root: Path | None, name: str) -> ConfigGetPayload:
    setting = by_name(name)
    return ConfigGetPayload(setting=row(setting, file.read(readable(root))))


def _confirmed_save(
    root: Path, edits: dict[str, str], stamp: str, review: checks.Review, confirm: Confirm
) -> ConfigSavePayload:
    if review.errors:
        raise Refusal("not saved: " + "; ".join(review.errors.values()))
    saved = bool(review.changes) and confirm(review)
    if saved:
        save.save(root, edits, stamp)
    return ConfigSavePayload(
        changes=change_rows(review), warnings=list(review.warnings), saved=saved
    )


@results.command(SET)
def build_config_set(
    root: Path | None, pairs: list[str], yes: bool, confirm: Confirm
) -> ConfigSavePayload:
    root = writable(root)
    edits = dict(zip(pairs[::2], pairs[1::2]))
    current = file.read(root)
    review = checks.review(root, current, edits)
    return _confirmed_save(root, edits, current.stamp, review, (lambda _: True) if yes else confirm)


def _answer(setting: Setting, value: str, ask: Ask) -> str | None:
    absent = available.missing()
    offered = replace(setting, choices=available.choices(setting, absent))
    problem = ""
    while True:
        text = ask(offered, value, problem)
        if not text:
            return None
        try:
            parsed = values.parse(setting, text)
        except Refusal as exc:
            problem = str(exc)
            continue
        problem = available.unusable(setting, parsed, absent) or ""
        if text == value or not problem:
            return text


@results.command(WIZARD)
def build_config_wizard(root: Path | None, ask: Ask, confirm: Confirm) -> ConfigSavePayload:
    root = writable(root)
    current = file.read(root)
    edits = {}
    for setting in (s for s in SETTINGS if s.guided):
        text = _answer(setting, values.to_text(current.values[setting.name]), ask)
        if text is not None:
            edits[setting.name] = text
    review = checks.review(root, current, edits)
    return _confirmed_save(root, edits, current.stamp, review, confirm)
