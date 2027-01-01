"""The words a spelling check accepts: the project's `content/style/spelling.txt`, the draft's
glossary, and author surnames and title words from the ledger.
"""

import json
import re
import unicodedata
from collections.abc import Iterable
from contextlib import AbstractContextManager
from functools import lru_cache
from pathlib import Path

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.corpus import bib_names, ledger
from chitragupta.core.draft import _versioned_json
from chitragupta.core.draft.dossier._glossary import glossary_terms
from chitragupta.core.draft.dossier_files import SCOPE_MD, DossierError, dossier_dir
from chitragupta.core.refusals import UsageRefused

RULE = "chitragupta.Spelling"
BUSY = "Another change to the word list is under way. Try again in a moment."
_POSSESSIVE = re.compile(r"['’]s\Z", re.IGNORECASE)
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_ONE = re.compile(r"[^\s\x00-\x1f\x7f]{1,100}")


def fold(word: str) -> str:
    return unicodedata.normalize("NFC", word).replace("’", "'").casefold()


def is_known(word: str, known: frozenset[str]) -> bool:
    key = fold(word)
    return key in known or _POSSESSIVE.sub("", key) in known


def _lines() -> list[str]:
    """As written, line ends kept."""
    path = config.SPELLING_WORDS_PATH
    try:
        return path.read_bytes().decode("utf-8-sig").splitlines(keepends=True)
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError) as exc:
        raise UsageRefused(f"{path} cannot be read as UTF-8 text: {exc}") from exc


def _word_of(line: str) -> str:
    """Empty for a blank line or a comment."""
    text = line.strip()
    return "" if text.startswith("#") else text


def read_words() -> list[str]:
    return [word for word in map(_word_of, _lines()) if word]


def one_word(word: str) -> str:
    if not _ONE.fullmatch(word) or word[0] == "#":
        raise UsageRefused(f"{word!r} is not one word: it is empty, holds a space or starts `#`.")
    return word


def _listed(word: str) -> str:
    return _POSSESSIVE.sub("", one_word(word)) or word


def _locked() -> AbstractContextManager[None]:
    return _versioned_json.locked(config.SPELLING_WORDS_PATH.with_name(".spelling.lock"), BUSY)


def _save(lines: list[str]) -> None:
    write_atomically(config.SPELLING_WORDS_PATH, "".join(lines).encode("utf-8"))


def add_word(word: str) -> bool:
    """False when the list holds it already, in any case."""
    word = _listed(word)
    with _locked():
        lines = _lines()
        if fold(word) in {fold(_word_of(line)) for line in lines}:
            return False
        ending = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
        if lines and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += ending
        _save([*lines, word + ending])
    return True


def remove_word(word: str) -> bool:
    """False when the list does not hold it."""
    word = _listed(word)
    with _locked():
        lines = _lines()
        kept = [line for line in lines if fold(_word_of(line)) != fold(word)]
        if len(kept) == len(lines):
            return False
        _save(kept)
    return True


_BRACES = str.maketrans("", "", "{}")


def _split(texts: Iterable[str]) -> dict[str, str]:
    """`{folded: as written}`."""
    return {
        fold(word): word
        for text in texts
        for word in _WORD.findall(unicodedata.normalize("NFC", text.translate(_BRACES)))
    }


def _stamp(path: Path) -> tuple[int, int] | None:
    try:
        found = path.stat()
    except OSError:
        return None
    return found.st_mtime_ns, found.st_size


def _surnames(raw: str | None) -> list[str]:
    try:
        field = json.loads(raw or "{}").get("author", "")
    except (ValueError, AttributeError):
        return []
    names, _truncated = bib_names.split_authors(str(field))
    return [bib_names.split_name(name)[1] for name in names]


@lru_cache(maxsize=2)
def _ledger_words(path: Path, _changed: tuple[int, int] | None) -> dict[str, str]:
    try:
        with ledger.unreadable_refused(), ledger.reading() as con:
            rows = con.execute("SELECT title, bib_fields FROM items").fetchall()
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger):
        return {}
    return _split(text for title, raw in rows for text in (title or "", *_surnames(raw)))


@lru_cache(maxsize=8)
def _glossary_words(draft: Path, _changed: tuple[int, int] | None) -> dict[str, str]:
    return _split(glossary_terms(draft))


def cased_words(draft: Path | None) -> dict[str, str]:
    """`{folded: as written}`, the word list's form first. Each source is read again only when its
    file changes.
    """
    found = dict(_ledger_words(config.LEDGER_PATH, _stamp(config.LEDGER_PATH)))
    if draft is not None:
        try:
            scope = dossier_dir(draft) / SCOPE_MD
        except DossierError:
            pass
        else:
            found |= _glossary_words(draft, _stamp(scope))
    return found | {fold(word): word for word in read_words()}


def known_words(draft: Path | None) -> frozenset[str]:
    return frozenset(cased_words(draft))
