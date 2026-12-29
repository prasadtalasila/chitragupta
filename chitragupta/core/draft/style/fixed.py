"""Style fixes applied to a draft, kept in the dossier's `style-fixed.md`, one row per occurrence
id.

A failure is a note, never a refusal: the draft is already written.
"""

import datetime
import re
from collections import Counter
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core import events
from chitragupta.core.draft.style import _saved_rows, fix as style_fix
from chitragupta.core.draft.dossier import STYLE_FIXED_MD
from chitragupta.core.draft.style.occurrences import (
    group_id,
    occurrence_id,
    sentence_at,
    sentence_in,
)
from chitragupta.core.refusals import Refusal

_COLUMNS = ("id", "rule", "match", "replacement", "sentence", "date", "by")


class FixedRow(TypedDict):
    id: str
    rule: str
    match: str
    # The rule's own word, before the match's capital is copied to it; "" for a removal.
    replacement: str
    sentence: str
    date: str
    by: Literal["person", "agent"]


class SavedFix(NamedTuple):
    id: str
    rule: str
    match: str
    replacement: str


def read_in(dossier: Path) -> dict[str, FixedRow]:
    rows = _saved_rows.read_rows(dossier / STYLE_FIXED_MD, _COLUMNS)
    return {
        row["id"]: {**row, "by": _saved_rows.maker(row["by"])}  # type: ignore[typeddict-item]
        for row in rows
    }


def read(draft: Path) -> dict[str, FixedRow]:
    path = _saved_rows.path_of(draft, STYLE_FIXED_MD)
    return {} if path is None else read_in(path.parent)


def _row(fix: SavedFix, sentence: str, by: Literal["person", "agent"]) -> FixedRow:
    return {
        "id": fix.id,
        "rule": fix.rule,
        "match": fix.match,
        "replacement": fix.replacement,
        "sentence": _saved_rows.shortened(sentence),
        "date": datetime.date.today().isoformat(),
        "by": by,
    }


def _merged(kept: dict[str, FixedRow], rows: list[FixedRow]) -> dict[str, FixedRow]:
    """An agent's fix never replaces a person's of the same place."""
    for row in rows:
        old = kept.get(row["id"])
        if old is None or old["by"] == "agent" or row["by"] == "person":
            kept[row["id"]] = row
    return kept


def _add(draft: Path, rows: list[FixedRow]) -> bool:
    """Whether any of them is now in the record."""
    path = _saved_rows.path_of(draft, STYLE_FIXED_MD)
    if not rows or path is None or not path.parent.is_dir():
        return False
    try:
        kept = _merged(read(draft), rows)
        _saved_rows.write_rows(path, "Applied style fixes", _COLUMNS, kept.values())
    except (OSError, ValueError, Refusal) as error:
        events.note(f"[warning] the style fixes in {draft.name} were not recorded: {error}")
        return False
    return any(kept[row["id"]] is row for row in rows)


def _saved(edit: style_fix.Edit) -> SavedFix:
    fix = edit.occurrence["fix"]
    offered = fix.get("replacements")
    replacement = offered[fix["edits"].index(edit.edit)] if offered else ""
    return SavedFix(edit.occurrence["id"], edit.finding["rule"], edit.finding["match"], replacement)


def record(
    draft: Path, text: str, edits: list[style_fix.Edit]
) -> Literal["person", "agent"] | None:
    """`text` is the draft's before the fixes. None when nothing was recorded."""
    by = _saved_rows.made_by()
    rows = []
    for edit in edits:
        place = edit.occurrence
        sentence = sentence_at(text, place["line"], place.get("column"))
        rows.append(_row(_saved(edit), sentence, by))
    return by if _add(draft, rows) else None


def _whole(match: str, flags: int = 0) -> re.Pattern[str]:
    """`_` is no part of a word: Markdown's `_very_` is the word "very"."""
    before = r"(?<![^\W_])" if match[:1].isalnum() else ""
    after = r"(?![^\W_])" if match[-1:].isalnum() else ""
    return re.compile(before + re.escape(match) + after, flags)


class _Places(NamedTuple):
    # By the id a finding there would have.
    sentences: dict[str, str]
    # How many of the word each case-folded sentence has, its copies counted together, as an id's
    # index is.
    held: Counter[str]


def _places(lines: list[str], rule: str, match: str) -> _Places:
    group, word, places = group_id(rule, match), _whole(match), _Places({}, Counter())
    for number, line in enumerate(lines, 1):
        for found in word.finditer(line):
            sentence = sentence_in(lines, number, found.start() + 1)
            same = sentence.casefold()
            ident = occurrence_id(group, sentence, places.held[same])
            places.sentences[ident] = sentence
            places.held[same] += 1
    return places


def _gone(before: str, after: str, match: str) -> int:
    word = _whole(match, re.IGNORECASE)
    return len(word.findall(before)) - len(word.findall(after))


def record_saved(draft: Path, before: str, after: str, fixes: Sequence[SavedFix]) -> None:
    """`fixes` is a page's word, so each is believed only where `before` has its place, and no more
    of them than the place's sentence, and the whole text, lost of the word.
    """
    old, new = before.split("\n"), after.split("\n")
    places = cache(lambda rule, match: (_places(old, rule, match), _places(new, rule, match)))
    gone = cache(lambda match: _gone(before, after, match))
    recorded: Counter[tuple[str, ...]] = Counter()
    rows = []
    for fix in {fix.id: fix for fix in fixes if fix.match.strip()}.values():
        was, now = places(fix.rule, fix.match)
        sentence = was.sentences.get(fix.id)
        if sentence is None:
            continue
        same = sentence.casefold()
        word, place = (fix.match.casefold(),), (fix.rule, fix.match, same)
        lost = was.held[same] - now.held[same]
        if recorded[place] < lost and recorded[word] < gone(fix.match):
            recorded.update((place, word))
            rows.append(_row(fix, sentence, "person"))
    _add(draft, rows)
