"""`config.toml` read into every setting's value, and written back from them."""

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.project_root import PROJECT_MARKER
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import SETTINGS, values
from chitragupta.core.settings.spec import Setting

HEADER = (
    "# Written by chitragupta. Only values that differ from the default are listed;\n"
    "# config.toml.example and docs/CONFIG.md describe every setting.\n"
)


@dataclass(frozen=True)
class Current:
    path: Path
    values: dict[str, object]
    unknown: tuple[str, ...]
    stamp: str


def _load(path: Path) -> tuple[dict, str]:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return {}, ""
    try:
        parsed = tomllib.loads(data.decode("utf-8"))
    except UnicodeDecodeError:
        raise Refusal(f"{path} is not UTF-8 text; fix it, then run this again") from None
    except tomllib.TOMLDecodeError as exc:
        raise Refusal(f"{path} is not valid TOML: {exc}; fix it, then run this again") from None
    return parsed, hashlib.sha256(data).hexdigest()


def _unknown(document: dict) -> tuple[str, ...]:
    known = {setting.name for setting in SETTINGS}
    found = []
    for table, entries in document.items():
        if not isinstance(entries, dict):
            found.append(table)
            continue
        found.extend(f"{table}.{key}" for key in entries if f"{table}.{key}" not in known)
    return tuple(found)


def _value(setting: Setting, document: dict) -> object:
    table = document.get(setting.table)
    if not isinstance(table, dict) or setting.key not in table:
        return setting.default
    raw = table[setting.key]
    try:
        return values.parse(setting, values.to_text(raw))
    except Refusal:
        # Kept as written, so the review flags it.
        return raw


def read(root: Path) -> Current:
    path = root / PROJECT_MARKER
    document, stamp = _load(path)
    found = {setting.name: _value(setting, document) for setting in SETTINGS}
    return Current(path, found, _unknown(document), stamp)


def _toml(value: object) -> str:
    if value is None:
        return '"off"'
    if isinstance(value, bool):
        return values.to_text(value)
    if isinstance(value, int | float):
        return repr(value)
    # JSON's escapes are TOML's, but for DEL, which TOML wants escaped.
    return json.dumps(str(value), ensure_ascii=False).replace("\x7f", "\\u007f")


def render(found: dict[str, object]) -> str:
    tables: dict[str, list[str]] = {}
    for setting in SETTINGS:
        value = found[setting.name]
        if value != setting.default:
            line = f"# {setting.help}\n{setting.key} = {_toml(value)}\n"
            tables.setdefault(setting.table, []).append(line)
    return HEADER + "".join(f"\n[{table}]\n{''.join(lines)}" for table, lines in tables.items())
