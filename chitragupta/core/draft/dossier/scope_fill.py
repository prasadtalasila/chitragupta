"""Fill the blanks `init` leaves in `scope.md` with what a person declared."""

import re
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.dossier_files import DossierError, dossier_dir
from chitragupta.core.draft.dossier._language import check_language
from chitragupta.core.draft.scope_md import hold
from chitragupta.core.draft.scope_sections import section_rows
from chitragupta.core.profile.cards import usable
from chitragupta.core.refusals import Refusal
from chitragupta.core.wording import one_line

_ARROW = " -> "
_BREAKS_SCOPE = re.compile(r"^[ \t]{0,3}#{1,6}\s|<!--|-->", re.MULTILINE)


class NewScope(TypedDict, total=False):
    reader: str
    covers: str
    does_not_cover: str
    language: str
    card: str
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


def _set_field(text: str, key: str, value: str) -> str:
    return text.replace(f"- {key}:\n", f"- {key}: {value}\n", 1)


def _set_list(text: str, key: str, items: list[str]) -> str:
    block = "".join(f"  - {item}\n" for item in items)
    return text.replace(f"- {key}:\n", f"- {key}:\n{block}", 1)


def _fill_section(text: str, heading: str, body: str) -> str:
    rows, (_, first, end) = text.split("\n"), section_rows(text, heading)
    kept = "\n".join(rows[first + 1 : end]).strip()
    joined = [part for part in (kept, body.strip()) if part]
    return "\n".join([*rows[:first], f"## {heading}", "", "\n\n".join(joined), "", *rows[end:]])


def _objection_lines(scope: NewScope) -> list[str]:
    lines = []
    for objection, section in scope.get("objections", []):
        text, place = one_line(objection), one_line(section)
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
    if scope.get("card", "").strip():
        try:
            usable(scope["card"])
        except Refusal as exc:
            raise DossierError(str(exc)) from exc


def fill_scope(draft: Path, scope: NewScope) -> None:
    objections = _objection_lines(scope)
    held = hold(dossier_dir(draft))
    text = held.lf()
    for name, key in _FIELDS.items():
        if one_line(scope.get(name, "")):
            text = _set_field(text, key, one_line(scope[name]))
    terms = [one_line(term) for term in scope.get("key_terms", []) if one_line(term)]
    if terms:
        text = _set_list(text, "key_terms", terms)
    if objections:
        text = _set_list(text, "objections", objections)
    for name, heading in _SECTIONS.items():
        if scope.get(name, "").strip():
            text = _fill_section(text, heading, scope[name])
    held.save_lf("The change to scope.md", text)
