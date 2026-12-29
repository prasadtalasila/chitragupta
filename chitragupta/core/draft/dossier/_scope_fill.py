"""Fill the blanks `init` leaves in `scope.md` with what a person declared."""

import re
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.dossier_files import SCOPE_MD, DossierError, dossier_dir
from chitragupta.core.draft.dossier._language import check_language

_ARROW = " -> "
_BREAKS_SCOPE = re.compile(r"^[ \t]{0,3}#{1,6}\s|<!--|-->", re.MULTILINE)


class NewScope(TypedDict, total=False):
    reader: str
    covers: str
    does_not_cover: str
    language: str
    condition: str
    consequence: str
    question: str
    key_terms: list[str]
    objections: list[tuple[str, str]]


_SECTIONS = {"reader": "Reader", "covers": "Covers", "does_not_cover": "Does not cover"}
_FIELDS = {
    "condition": "problem.condition",
    "consequence": "problem.consequence",
    "question": "question",
}


def _line(text: str) -> str:
    return " ".join(text.split())


def _set_field(text: str, key: str, value: str) -> str:
    return text.replace(f"- {key}:\n", f"- {key}: {value}\n", 1)


def _set_list(text: str, key: str, items: list[str]) -> str:
    block = "".join(f"  - {item}\n" for item in items)
    return text.replace(f"- {key}:\n", f"- {key}:\n{block}", 1)


def _fill_section(text: str, heading: str, body: str) -> str:
    pattern = re.compile(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", re.DOTALL | re.MULTILINE)
    found = pattern.search(text)
    kept = found.group(1).strip()
    joined = "\n\n".join(part for part in (kept, body.strip()) if part)
    return f"{text[: found.start()]}## {heading}\n\n{joined}\n\n{text[found.end() :]}"


def _objection_lines(scope: NewScope) -> list[str]:
    lines = []
    for objection, section in scope.get("objections", []):
        text, place = _line(objection), _line(section)
        if not text:
            raise DossierError("An objection needs some text.")
        if _ARROW in f" {text} ":
            raise DossierError(f"An objection cannot contain {_ARROW.strip()!r}: {text!r}.")
        lines.append(f"{text}{_ARROW}{place}" if place else text)
    return lines


def check_scope(scope: NewScope) -> None:
    _objection_lines(scope)
    for name in _SECTIONS:
        if _BREAKS_SCOPE.search(scope.get(name, "")):
            raise DossierError(
                f"{name} cannot hold a heading line or an HTML comment: scope.md would misread it."
            )
    if scope.get("language", "").strip():
        try:
            check_language(scope["language"])
        except ValueError as exc:
            raise DossierError(str(exc)) from exc


def fill_scope(draft: Path, scope: NewScope) -> None:
    objections = _objection_lines(scope)
    target = dossier_dir(draft) / SCOPE_MD
    text = target.read_text(encoding="utf-8")
    for name, key in _FIELDS.items():
        if _line(scope.get(name, "")):
            text = _set_field(text, key, _line(scope[name]))
    terms = [_line(term) for term in scope.get("key_terms", []) if _line(term)]
    if terms:
        text = _set_list(text, "key_terms", terms)
    if objections:
        text = _set_list(text, "objections", objections)
    for name, heading in _SECTIONS.items():
        if scope.get(name, "").strip():
            text = _fill_section(text, heading, scope[name])
    target.write_text(text, encoding="utf-8")
