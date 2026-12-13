"""`dossier init --prepare FILE.json`: the scope and outline a person declared."""

import json
from typing import Any, get_type_hints

from chitragupta.core.draft.dossier._outline_write import NewSection
from chitragupta.core.draft.dossier._scope_fill import NewScope
from chitragupta.core.refusals import UsageRefused

_TOP = {"scope", "sections"}


def _object(value: Any, where: str, allowed: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise UsageRefused(f"--prepare: {where} must be a JSON object.")
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise UsageRefused(f"--prepare: unknown key {unknown[0]!r} in {where}.")
    return value


def _scope(value: Any) -> NewScope:
    fields = _object(value, "scope", set(get_type_hints(NewScope)))
    pairs = fields.get("objections", [])
    if not isinstance(pairs, list) or any(
        not isinstance(pair, list) or len(pair) != 2 for pair in pairs
    ):
        raise UsageRefused("--prepare: objections must be a list of [objection, section] pairs.")
    return NewScope(**{**fields, **({"objections": [tuple(p) for p in pairs]} if pairs else {})})


def _section(value: Any) -> NewSection:
    needed = set(get_type_hints(NewSection))
    fields = _object(value, "a section", needed)
    missing = sorted(needed - set(fields))
    if missing:
        raise UsageRefused(f"--prepare: a section lacks {missing[0]!r}.")
    return NewSection(**fields)


def load(path: str | None) -> tuple[NewScope | None, list[NewSection] | None]:
    if path is None:
        return None, None
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise UsageRefused(f"--prepare: cannot read {path} as JSON: {exc}") from exc
    top = _object(data, "the file", _TOP)
    sections = top.get("sections")
    if sections is not None and not isinstance(sections, list):
        raise UsageRefused("--prepare: sections must be a list.")
    return (
        _scope(top["scope"]) if "scope" in top else None,
        [_section(item) for item in sections] if sections is not None else None,
    )
