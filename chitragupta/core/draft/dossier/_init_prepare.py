"""`dossier init --prepare FILE.json`: the scope and outline a person declared."""

import json
from typing import Any, get_type_hints

from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._outline_write import NewSection, checked_outline
from chitragupta.core.draft.dossier._scope_fill import NewScope, check_scope
from chitragupta.core.refusals import UsageRefused

_TOP = {"scope", "sections"}


def _object(value: Any, where: str, allowed: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise UsageRefused(f"--prepare: {where} must be a JSON object.")
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise UsageRefused(f"--prepare: unknown key {unknown[0]!r} in {where}.")
    return value


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str):
        raise UsageRefused(f"--prepare: {where} must be a string.")
    return value


def _texts(value: Any, where: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise UsageRefused(f"--prepare: {where} must be a list of strings.")
    return value


def _scope(value: Any) -> NewScope:
    hints = get_type_hints(NewScope)
    fields = _object(value, "scope", set(hints))
    out: dict[str, Any] = {}
    for name, field in fields.items():
        if name == "key_terms":
            out[name] = _texts(field, "key_terms")
        elif name == "objections":
            if not isinstance(field, list) or any(
                not isinstance(pair, list)
                or len(pair) != 2
                or any(not isinstance(part, str) for part in pair)
                for pair in field
            ):
                raise UsageRefused(
                    "--prepare: objections must be a list of [objection, section] pairs of strings."
                )
            out[name] = [tuple(pair) for pair in field]
        elif name == "language" and not _text(field, name).strip():
            continue
        else:
            out[name] = _text(field, name)
    return NewScope(**out)


def _section(value: Any) -> NewSection:
    needed = set(get_type_hints(NewSection))
    fields = _object(value, "a section", needed)
    missing = sorted(needed - set(fields))
    if missing:
        raise UsageRefused(f"--prepare: a section lacks {missing[0]!r}.")
    return NewSection(
        heading=_text(fields["heading"], "heading"),
        brief=_text(fields["brief"], "brief"),
        claims=_texts(fields["claims"], "claims"),
        queries=_texts(fields["queries"], "queries"),
    )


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
    scope = _scope(top["scope"]) if "scope" in top else None
    drafted = [_section(item) for item in sections] if sections is not None else None
    try:
        if scope is not None:
            check_scope(scope)
        if drafted:
            checked_outline(drafted)
    except DossierError as exc:
        raise UsageRefused(f"--prepare: {exc}") from exc
    return scope, drafted
