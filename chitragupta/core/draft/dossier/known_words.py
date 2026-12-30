"""The words a draft's reader knows: bullets under `### <card>` in the `## Reader` section of
`scope.md`, each with the sentences it was met in. A term is a model's words and a sentence is the
draft's, so both are written so that no other reader of `scope.md` can take them for its own.
"""

import re
import unicodedata
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft.dossier._draft_fingerprint import _DRAFT_DIGEST_LINE
from chitragupta.core.draft.dossier_files import SCOPE_MD, DossierError, dossier_dir
from chitragupta.core.failures import decoded
from chitragupta.core.journal import write_unchanged
from chitragupta.core.markup.structure import COMMENT
from chitragupta.core.profile import term_key
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound
from chitragupta.core.wording import one_line

_BULLET = re.compile(r"[-*+][ \t]+(\S.*)")
_SENTENCE = re.compile(r"[ \t]*>[ \t]*(\S.*)")
# A comment would hide the lines after it, and `- style:` is a field wherever it stands. One more
# backslash is written before the sign, and one is taken off when it is read.
_COMMENT_SIGN = (re.compile(r"(<)(\\*)(?=!--)"), re.compile(r"(<)\\(\\*)(?=!--)"))
_FIELD_SIGN = (re.compile(r"\A([\w. ]+)(\\*)(?=:)"), re.compile(r"\A([\w. ]+)\\(\\*)(?=:)"))


class Word(NamedTuple):
    term: str
    sentences: tuple[str, ...]


class Words(NamedTuple):
    words: list[Word]
    # The lines, from 1, that are neither a word nor a sentence.
    unread: list[int]


class _Entry(NamedTuple):
    term: str
    row: int
    # Each sentence and its row.
    sentences: list[tuple[int, str]]


class _Part(NamedTuple):
    # Its heading's row, and the row after its last.
    first: int
    end: int
    entries: list[_Entry]
    unread: list[int]


def cleaned(text: str) -> str:
    return one_line(
        "".join(c for c in text if c.isspace() or unicodedata.category(c) not in ("Cc", "Cs"))
    )


def word_key(term: str) -> str:
    return term_key(cleaned(term))


def _written(text: str, *signs: tuple[re.Pattern, re.Pattern]) -> str:
    text = cleaned(text)
    for sign, _ in signs:
        text = sign.sub(lambda found: f"{found[1]}{found[2]}\\", text)
    return text


def _read(text: str, *signs: tuple[re.Pattern, re.Pattern]) -> str:
    for _, sign in signs:
        text = sign.sub(r"\1\2", text)
    return cleaned(text)


def _seen(text: str) -> list[str]:
    """The lines without their ends and with each comment blanked, so that each keeps its row."""
    blank = COMMENT.sub(lambda found: re.sub(r"[^\n]", " ", found.group()), text)
    return [line.rstrip() for line in blank.removeprefix("﻿").split("\n")]


def _reader(seen: list[str]) -> tuple[int, int] | None:
    first = next((row for row, line in enumerate(seen) if line == "## Reader"), None)
    if first is None:
        return None
    later = range(first + 1, len(seen))
    return first, next((row for row in later if seen[row].startswith(("# ", "## "))), len(seen))


def _part(seen: list[str], first: int, end: int) -> _Part:
    entries: list[_Entry] = []
    unread = []
    for row in range(first + 1, end):
        line = seen[row]
        if not line or _DRAFT_DIGEST_LINE.match(line):
            continue
        if bullet := _BULLET.fullmatch(line):
            entries.append(_Entry(_read(bullet[1], _FIELD_SIGN, _COMMENT_SIGN), row, []))
        elif entries and (said := _SENTENCE.fullmatch(line)):
            entries[-1].sentences.append((row, _read(said[1], _COMMENT_SIGN)))
        else:
            unread.append(row + 1)
    return _Part(first, end, entries, unread)


def _parts(text: str, card: str) -> Iterator[_Part]:
    seen = _seen(text)
    section = _reader(seen)
    if section is None:
        return
    rows = [row for row in range(*section) if seen[row].startswith("### ")]
    for first, end in zip(rows, [*rows, section[1]][1:], strict=True):
        if seen[first][4:].strip() == card:
            yield _part(seen, first, end)


def words_in(text: str, card: str) -> Words:
    held: dict[str, Word] = {}
    unread = []
    for part in _parts(text, card):
        unread += part.unread
        for entry in part.entries:
            before = held.get(word_key(entry.term), Word(entry.term, ()))
            said = (*before.sentences, *(sentence for _, sentence in entry.sentences))
            held[word_key(entry.term)] = Word(before.term, said)
    return Words(list(held.values()), unread)


def _put(lines: list[str], at: int, new: list[str], ending: str) -> str:
    """Only the file's last line may lack a line end."""
    added = [f"{line}{ending}" for line in new]
    before, after = lines[:at], lines[at:]
    if not after:
        before[-1] = f"{before[-1].removesuffix(ending)}{ending}"
        added[-1] = new[-1]
    return "\n".join([*before, *added, *after])


def _last_said(lines: list[str], part: _Part) -> int:
    return max(
        row for row in range(part.first, part.end) if row == part.first or lines[row].strip()
    )


def with_word(text: str, card: str, term: str, sentence: str, beside: bool) -> str:
    """`beside`: a word already there takes the sentence too, since it was met in another sense."""
    lines, section = text.split("\n"), _reader(_seen(text))
    if section is None:
        raise DossierError(f"{SCOPE_MD} has no `## Reader` heading to keep the word under; add it.")
    ending = "\r" if lines[section[0]].endswith("\r") else ""
    said = f"  > {_written(sentence, _COMMENT_SIGN)}"
    parts = list(_parts(text, card))
    same = [e for part in parts for e in part.entries if word_key(e.term) == word_key(term)]
    if same:
        met = {key for entry in same for _, key in entry.sentences}
        if not beside or cleaned(sentence) in met:
            return text
        if same[0].sentences:
            return _put(lines, same[0].sentences[-1][0] + 1, [said], ending)
        # The blank line tells that the word stood here with no sentence, and stays without it.
        return _put(lines, same[0].row + 1, ["", said], ending)
    new = [f"- {_written(term, _FIELD_SIGN, _COMMENT_SIGN)}", said]
    if parts:
        return _put(lines, _last_said(lines, parts[0]) + 1, new, ending)
    # Whole with its blank line, so that taking the part off gives back the bytes there were.
    tail = [""] if section[1] < len(lines) or not lines[-1].strip() else []
    return _put(lines, section[1], [f"### {card}", "", *new, *tail], ending)


def _rows_of(lines: list[str], entry: _Entry, sentence: str | None) -> set[int]:
    said = {row for row, text in entry.sentences if sentence in (None, text)}
    if (sentence is not None and not said) or len(said) < len(entry.sentences):
        return said
    if sentence is not None and not lines[entry.row + 1].strip():
        return {entry.row + 1, *said}
    return {entry.row, *said}


def without_word(text: str, card: str, term: str, sentence: str | None = None) -> str:
    """With `sentence`, that one alone goes, and the word too when it came with it."""
    lines, gone = text.split("\n"), set[int]()
    wanted = None if sentence is None else cleaned(sentence)
    for part in _parts(text, card):
        named = [entry for entry in part.entries if word_key(entry.term) == word_key(term)]
        rows = {row for entry in named for row in _rows_of(lines, entry, wanted)}
        left = [row for row in range(part.first + 1, part.end) if row not in rows]
        if rows and not any(lines[row].strip() for row in left):
            rows = set(range(part.first, part.end))
        gone |= rows
    kept = [line for row, line in enumerate(lines) if row not in gone]
    if len(lines) - 1 in gone:
        kept[-1] = kept[-1].removesuffix("\r")
    return "\n".join(kept)


def known_words(draft: Path, card: str) -> Words:
    path = dossier_dir(draft) / SCOPE_MD
    return words_in(decoded(path.read_bytes(), path), card) if path.is_file() else Words([], [])


def _edited(draft: Path, change: Callable[[str], str]) -> bool:
    path = dossier_dir(draft) / SCOPE_MD
    if path.is_symlink():
        raise DossierError(f"{path} is a symlink, and is not written through.")
    if not path.is_file():
        raise NotFound(
            f"{draft} has no {SCOPE_MD}, where its reader's known words are kept. Run "
            f"`{prog_for('draft')} dossier init {draft} --genre <genre>` first."
        )
    held = path.read_bytes()
    before = decoded(held, path)
    after = change(before)
    if after == before:
        return False
    write_unchanged(f"The change to {SCOPE_MD}", path, held, after.encode("utf-8"))
    return True


def mark_known(draft: Path, card: str, term: str, sentence: str, beside: bool) -> bool:
    """False when the word was there already."""
    return _edited(draft, lambda text: with_word(text, card, term, sentence, beside))


def forget_known(draft: Path, card: str, term: str, sentence: str | None = None) -> bool:
    """False when the word was not there."""
    return _edited(draft, lambda text: without_word(text, card, term, sentence))
