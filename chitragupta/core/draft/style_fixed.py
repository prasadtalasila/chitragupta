"""Style fixes applied to a draft, kept in the dossier's `style-fixed.md`, one row per occurrence
id.

A failure is a note, never a refusal: the draft is already written.
"""

import datetime
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core import events
from chitragupta.core.draft import _style_table, style_fix
from chitragupta.core.draft.dossier import STYLE_FIXED_MD
from chitragupta.core.draft.style_occurrences import group_id, occurrence_id, sentence_at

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


def read(draft: Path) -> dict[str, FixedRow]:
    path = _style_table.path_of(draft, STYLE_FIXED_MD)
    rows = [] if path is None else _style_table.read_rows(path, _COLUMNS)
    return {
        row["id"]: {**row, "by": _style_table.maker(row["by"])}  # type: ignore[typeddict-item]
        for row in rows
    }


def _row(fix: SavedFix, sentence: str, by: Literal["person", "agent"]) -> FixedRow:
    return {
        "id": fix.id,
        "rule": fix.rule,
        "match": fix.match,
        "replacement": fix.replacement,
        "sentence": _style_table.shortened(sentence),
        "date": datetime.date.today().isoformat(),
        "by": by,
    }


def _add(draft: Path, rows: list[FixedRow]) -> None:
    path = _style_table.path_of(draft, STYLE_FIXED_MD)
    if not rows or path is None or not path.parent.is_dir():
        return
    try:
        kept = {**read(draft), **{row["id"]: row for row in rows}}
        _style_table.write_rows(path, "Applied style fixes", _COLUMNS, kept.values())
    except (OSError, ValueError) as error:
        events.note(f"[warning] the style fixes in {draft.name} were not recorded: {error}")


def _saved(edit: style_fix.Edit) -> SavedFix:
    fix = edit.occurrence["fix"]
    offered = fix.get("replacements")
    replacement = offered[fix["edits"].index(edit.edit)] if offered else ""
    return SavedFix(edit.occurrence["id"], edit.finding["rule"], edit.finding["match"], replacement)


def record(draft: Path, text: str, edits: list[style_fix.Edit]) -> None:
    """`text` is the draft's before the fixes."""
    by = _style_table.made_by()
    rows = []
    for edit in edits:
        place = edit.occurrence
        sentence = sentence_at(text, place["line"], place.get("column"))
        rows.append(_row(_saved(edit), sentence, by))
    _add(draft, rows)


def _whole(match: str, flags: int = 0) -> re.Pattern[str]:
    """`_` is no part of a word: Markdown's `_very_` is the word "very"."""
    before = r"(?<![^\W_])" if match[:1].isalnum() else ""
    after = r"(?![^\W_])" if match[-1:].isalnum() else ""
    return re.compile(before + re.escape(match) + after, flags)


def _places(text: str, rule: str, match: str) -> dict[str, str]:
    """The sentence of each place `match` has in `text`, by the id a finding there would have."""
    group, seen, places = group_id(rule, match), Counter[str](), {}
    for found in _whole(match).finditer(text):
        line = text.count("\n", 0, found.start()) + 1
        column = found.start() - text.rfind("\n", 0, found.start())
        sentence = sentence_at(text, line, column)
        places[occurrence_id(group, sentence, seen[sentence])] = sentence
        seen[sentence] += 1
    return places


def _gone(before: str, after: str, match: str) -> int:
    word = _whole(match, re.IGNORECASE)
    return len(word.findall(before)) - len(word.findall(after))


def record_saved(draft: Path, before: str, after: str, fixes: Sequence[SavedFix]) -> None:
    """`fixes` is a page's word, so each is believed only where `before` has its place and no more
    of one word than `after` has lost of it.
    """
    believed: dict[str, tuple[bool, SavedFix, str]] = {}
    for fix in fixes:
        sentence = _places(before, fix.rule, fix.match).get(fix.id) if fix.match.strip() else None
        if sentence is not None:
            undone = fix.id in _places(after, fix.rule, fix.match)
            believed[fix.id] = (undone, fix, sentence)
    recorded: Counter[str] = Counter()
    rows = []
    # Those whose place is gone first: they are the ones still made.
    for _, fix, sentence in sorted(believed.values(), key=lambda found: found[0]):
        word = fix.match.casefold()
        if recorded[word] < _gone(before, after, fix.match):
            recorded[word] += 1
            rows.append(_row(fix, sentence, "person"))
    _add(draft, rows)
