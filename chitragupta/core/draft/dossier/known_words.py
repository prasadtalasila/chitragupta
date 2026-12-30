"""The words a draft's reader knows: bullets under `### <card>` in the `## Reader` section of
`scope.md`, each with the sentences it was met in. A word marked where it means something else has
a bullet of its own, which says so. A term is a model's words and a sentence is the draft's, so both
are written so that no other reader of `scope.md` can take them for its own.
"""

import re
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft.dossier_files import SCOPE_MD, DossierError, dossier_dir
from chitragupta.core.draft.scope_md import hold, is_digest_line, text_of
from chitragupta.core.draft.scope_sections import (
    described_rows,
    left_open,
    section_rows,
    section_text,
)
from chitragupta.core.markup._prose_lines import _prose_lines
from chitragupta.core.profile import term_key
from chitragupta.core.profile.cards import may_be_read_as, stands
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound
from chitragupta.core.wording import one_line

_BULLET = re.compile(r"[-*+][ \t]+(\S.*)")
_SENTENCE = re.compile(r"[ \t]*>[ \t]*(\S.*)")
_HEADING = re.compile(r"[ \t]*#{1,6}[ \t]")
_MARK = re.compile(r"[ \t]*(?:#{1,6}|[-*+>]|\d+[.)])[ \t]+")
_OTHER = " (in another sense)"
# A comment would hide the lines after it, `- draft digest:` is read wherever it stands, and a term
# may end as the bullet of another sense does. One more backslash is written before the sign, and
# one is taken off when it is read.
_COMMENT_SIGN = (re.compile(r"(<)(\\*)(?=!--)"), re.compile(r"(<)\\(\\*)(?=!--)"))
_DIGEST_SIGN = (
    re.compile(r"\A(draft digest)(\\*)(?=:)"),
    re.compile(r"\A(draft digest)\\(\\*)(?=:)"),
)
_OTHER_SIGN = (
    re.compile(r"( )(\\*)(?=\(in another sense\)\Z)"),
    re.compile(r"( )\\(\\*)(?=\(in another sense\)\Z)"),
)
_TERM_SIGNS = (_COMMENT_SIGN, _DIGEST_SIGN, _OTHER_SIGN)


class Word(NamedTuple):
    term: str
    sentences: tuple[str, ...]
    # Whether these are sentences where it means something else than usual.
    other: bool = False


class Words(NamedTuple):
    words: list[Word]
    # The lines, from 1, that are neither a word nor a sentence.
    unread: list[int]


class _Entry(NamedTuple):
    term: str
    other: bool
    row: int
    # Each sentence and its row.
    sentences: list[tuple[int, str]]

    @property
    def key(self) -> tuple[str, bool]:
        return word_key(self.term), self.other


class _Part(NamedTuple):
    # Its heading's row, and the row after its last.
    first: int
    end: int
    card: str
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


def named(written: str) -> tuple[str, bool]:
    """The term, and whether it is meant in another sense, of a bullet's words."""
    other = written.endswith(_OTHER)
    return _read(written.removesuffix(_OTHER) if other else written, *_TERM_SIGNS), other


def _bullet(term: str, other: bool) -> str:
    return f"- {_written(term, *_TERM_SIGNS)}{_OTHER if other else ''}"


def _part(seen: list[str], first: int, end: int) -> _Part:
    entries: list[_Entry] = []
    unread = []
    for row in range(first + 1, end):
        line = seen[row]
        if not line or is_digest_line(line):
            continue
        if bullet := _BULLET.fullmatch(line):
            entries.append(_Entry(*named(bullet[1]), row, []))
        elif entries and (said := _SENTENCE.fullmatch(line)):
            entries[-1].sentences.append((row, _read(said[1], _COMMENT_SIGN)))
        else:
            unread.append(row + 1)
    return _Part(first, end, seen[first][4:].strip(), entries, unread)


def _parts(text: str) -> list[_Part]:
    found = section_rows(text, "Reader")
    if found is None:
        return []
    seen, first, end = found
    rows = [row for row in range(first, end) if seen[row].startswith("### ")]
    return [_part(seen, *each) for each in zip(rows, [*rows, end][1:], strict=True)]


def _of(text: str, card: str) -> list[_Part]:
    return [part for part in _parts(text) if part.card == card]


def words_in(text: str, card: str) -> Words:
    held: dict[tuple[str, bool], Word] = {}
    unread = []
    for part in _of(text, card):
        unread += part.unread
        for entry in part.entries:
            before = held.get(entry.key, Word(entry.term, (), entry.other))
            said = (*before.sentences, *(sentence for _, sentence in entry.sentences))
            held[entry.key] = before._replace(sentences=said)
    return Words(list(held.values()), unread)


def _known_rows(rows: list[str | None], part: _Part) -> set[int]:
    """All of a part that holds nothing but words, or nothing at all. Under a name no card has, a
    bullet without a sentence is the author's own: a press always writes one.
    """
    card = stands(part.card)
    known = (entry for entry in part.entries if card or entry.sentences)
    words = {row for entry in known for row in _rows_of(entry, None)}
    others = (rows[row] or "" for row in range(part.first + 1, part.end) if row not in words)
    if any(row.strip() and not is_digest_line(row) for row in others):
        return words
    return set(range(part.first, part.end))


def reader_text(text: str) -> str:
    """Whom the draft is for: the section without the words its reader knows, so that marking one
    never changes it. A heading of the author's own is theirs, with what stands under it.
    """
    rows = described_rows(text)
    parts = (part for part in _parts(text) if may_be_read_as(part.card))
    return section_text(text, "Reader", {row for part in parts for row in _known_rows(rows, part)})


def first_said(description: str) -> str:
    """Its first line of prose; where there is none, the first line."""
    lines = description.splitlines()
    said = [line.strip() for _, line in _prose_lines(lines) if line.strip()] or lines or [""]
    first = next((line for line in said if not _HEADING.match(line)), said[0])
    return first.removeprefix(mark[0]) if (mark := _MARK.match(first)) else first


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


def _open_block(text: str) -> str | None:
    line = left_open(text, "Reader")
    return line and (
        f"The code block that opens on line {line} of {SCOPE_MD} is not closed, and hides where "
        "the word goes. Close it first."
    )


def with_word(text: str, card: str, term: str, sentence: str, other: bool) -> str:
    """`other`: the word means something else in `sentence` than the reader knows it to."""
    if hidden := _open_block(text):
        raise DossierError(hidden)
    lines, section = text.split("\n"), section_rows(text, "Reader")
    if section is None:
        raise DossierError(f"{SCOPE_MD} has no `## Reader` heading to keep the word under; add it.")
    end = section[2]
    ending = "\r" if lines[section[1]].endswith("\r") else ""
    said = f"  > {_written(sentence, _COMMENT_SIGN)}"
    parts = _of(text, card)
    same = [e for part in parts for e in part.entries if e.key == (word_key(term), other)]
    if same:
        met = {key for entry in same for _, key in entry.sentences}
        if not other or cleaned(sentence) in met:
            return text
    # A bullet without a sentence is a person's own. Under it, the sentence would take it along when
    # it is taken off.
    if quoted := next((entry for entry in same if entry.sentences), None):
        return _put(lines, quoted.sentences[-1][0] + 1, [said], ending)
    new = [_bullet(term, other), said]
    if parts:
        return _put(lines, _last_said(lines, parts[0]) + 1, new, ending)
    # Whole with its blank lines, so that taking the part off gives back the bytes there were.
    cut_short = end == len(lines) and lines[-1].strip()
    lead, tail = ([""], []) if cut_short else ([], [""])
    return _put(lines, end, [*lead, f"### {card}", "", *new, *tail], ending)


def _rows_of(entry: _Entry, sentence: str | None) -> set[int]:
    said = {row for row, text in entry.sentences if sentence in (None, text)}
    kept = len(said) < len(entry.sentences) or not (said or sentence is None)
    return said if kept else {entry.row, *said}


def _whole(lines: list[str], part: _Part) -> range:
    """The blank line above a part goes with it where `with_word` put one: at the end of a file
    whose last line has no line end. Where text stands right above it, the file keeps its last line
    end.
    """
    last, blank = part.end == len(lines), not lines[part.first - 1].strip()
    if last and not blank and not lines[-1]:
        return range(part.first, part.end - 1)
    return range(part.first - 1 if last and blank and lines[-1].strip() else part.first, part.end)


def without_word(
    text: str, card: str, term: str, other: bool = False, sentence: str | None = None
) -> str:
    """With `sentence`, that one alone goes, and the word with its last one."""
    lines, gone = text.split("\n"), set[int]()
    wanted = None if sentence is None else cleaned(sentence)
    for part in _of(text, card):
        same = [entry for entry in part.entries if entry.key == (word_key(term), other)]
        rows = {row for entry in same for row in _rows_of(entry, wanted)}
        left = [row for row in range(part.first + 1, part.end) if row not in rows]
        if rows and not any(lines[row].strip() for row in left):
            rows = set(_whole(lines, part))
        gone |= rows
    kept = [line for row, line in enumerate(lines) if row not in gone]
    if len(lines) - 1 in gone:
        kept[-1] = kept[-1].removesuffix("\r")
    return "\n".join(kept)


def known_words(draft: Path, card: str) -> Words:
    return words_in(text_of(dossier_dir(draft)), card)


def _edited(draft: Path, change: Callable[[str], str]) -> bool:
    path = dossier_dir(draft) / SCOPE_MD
    if path.is_symlink():
        raise DossierError(f"{path} is a symlink, and is not written through.")
    if not path.is_file():
        raise NotFound(
            f"{draft} has no {SCOPE_MD}, where its reader's known words are kept. Run "
            f"`{prog_for('draft')} dossier init {draft} --genre <genre>` first."
        )
    held = hold(path.parent)
    after = change(held.text)
    if after == held.text:
        return False
    held.save(f"The change to {SCOPE_MD}", after)
    return True


def mark_known(draft: Path, card: str, term: str, sentence: str, other: bool = False) -> bool:
    """False when the word was there already."""

    def change(text: str) -> str:
        after = with_word(text, card, term, sentence, other)
        if after != text and words_in(after, card) == words_in(text, card):
            raise DossierError(
                f"A comment in {SCOPE_MD} is not closed, and would hide the word. Close it."
            )
        return after

    return _edited(draft, change)


def forget_known(
    draft: Path, card: str, term: str, other: bool = False, sentence: str | None = None
) -> bool:
    """False when the word was not there."""
    return _edited(draft, lambda text: without_word(text, card, term, other, sentence))
