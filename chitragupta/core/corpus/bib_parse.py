"""bibtexparser 2's splitter, read into the entry dicts bibtexparser 1.x returned, which everything
downstream is built on. The rules restated here must match 1.4.4: the first duplicate field wins, an
undefined macro is kept as written, nonstandard or fieldless entries are skipped (#888), duplicate
citekeys are both returned for `bib_integrity`, and LaTeX is decoded except in `file` (#964).
"""

import logging
import re
from dataclasses import dataclass

from bibtexparser.model import (
    Block,
    DuplicateBlockKeyBlock,
    DuplicateFieldKeyBlock,
    Entry,
    String,
)
from bibtexparser.splitter import Splitter

from chitragupta.core.citekey_safety import citekey_problem
from chitragupta.core.corpus import bib_integrity, bib_latex, bib_names

# A fixed name, not __name__: it is the name in every logs/pipeline.log line.
logger = logging.getLogger("chitragupta.bib_parse")

# bibtexparser 1.x's `bibdatabase.STANDARD_TYPES`, which 2.x dropped.
STANDARD_TYPES = frozenset(
    {
        "article",
        "book",
        "booklet",
        "conference",
        "inbook",
        "incollection",
        "inproceedings",
        "manual",
        "mastersthesis",
        "misc",
        "phdthesis",
        "proceedings",
        "techreport",
        "unpublished",
    }
)

# bibtexparser 1.x's `COMMON_STRINGS`, which `common_strings=True` loaded.
MONTHS = {
    "jan": "January",
    "feb": "February",
    "mar": "March",
    "apr": "April",
    "may": "May",
    "jun": "June",
    "jul": "July",
    "aug": "August",
    "sep": "September",
    "oct": "October",
    "nov": "November",
    "dec": "December",
}

_SPACES_AFTER_NEWLINE = re.compile(r"\n[^\S\n]+")

_BLOCK_START = bib_integrity.ENTRY_START_RE
_LINE_START_AT = re.compile(r"^[ \t]*@", re.MULTILINE)
_BACKSLASH_BEFORE_BRACE = re.compile(r"\\(?=[{}])")


@dataclass(frozen=True)
class _Masks:
    """Two private-use code points the file does not hold, standing in while 2.x splits it
    (`_masked`).
    """

    at: str
    backslash: str


def parse_entries(raw_text: str) -> list[dict]:
    text = raw_text.expandtabs()
    free = (chr(code) for code in range(0xE000, 0xF900) if chr(code) not in text)
    mask = _Masks(at=next(free), backslash=next(free))
    library = Splitter(_masked(text, mask)).split()
    strings = dict(MONTHS)
    entries = []
    for block in library.blocks:
        block = _recovered(block)
        if isinstance(block, String):
            strings[block.key.lower()] = _value(block.value, strings, mask)
        elif isinstance(block, Entry):
            record = _record(block, strings, mask)
            if record is not None:
                entries.append(record)
    return entries


def _masked(text: str, mask: _Masks) -> str:
    r"""`text` as 2.x has to see it to split where 1.x did; `_value` swaps the masks back. A
    backslash before a brace is masked: BibTeX and 1.x count `\}` as closing, 2.x does not. A
    line-start `@` inside a balanced block is masked, since 2.x starts a new block there and drops
    the entry. Unbalanced blocks are left for 2.x to recover from.
    """
    text = _BACKSLASH_BEFORE_BRACE.sub(mask.backslash, text)
    chars, resume = list(text), 0
    starts = list(_BLOCK_START.finditer(text))
    ats = {start.start(1) - 1 for start in starts}
    for start in starts:
        if start.start() < resume:
            continue
        end = _closing(text, start.end() - 1, ats)
        if end is None:
            continue
        for inner in _LINE_START_AT.finditer(text, start.end(), end):
            chars[inner.end() - 1] = mask.at
        resume = end + 1
    return "".join(chars)


def _closing(text: str, opener: int, ats: set[int]) -> int | None:
    """None when the braces never balance, or when a block start in `ats` comes first outside any
    value: scanning on past it makes a file of unclosed entries cost quadratic time.
    """
    depth, in_quotes = 0, False
    for token in bib_integrity.BLOCK_TOKEN_RE.finditer(text, opener + 1):
        index, char = token.start(), token.group()
        if char == "{":
            depth += 1
        elif char == "}":
            if depth == 0:
                return index if text[opener] == "{" else None
            depth -= 1
        elif char == ")" and depth == 0 and text[opener] == "(":
            return index
        elif char == '"' and depth == 0:
            in_quotes = not in_quotes
        elif char == "@" and index in ats and not (depth or in_quotes):
            return None
    return None


def _recovered(block: Block) -> Block:
    """The entry or string inside a block 2.x refused only for a duplicate citekey or field:
    `bib_integrity` relies on seeing them.
    """
    if isinstance(block, (DuplicateBlockKeyBlock, DuplicateFieldKeyBlock)):
        return block.ignore_error_block
    return block


def _record(entry: Entry, strings: dict[str, str], mask: _Masks) -> dict | None:
    entry_type = entry.entry_type.lower()
    if entry_type not in STANDARD_TYPES:
        logger.warning("Entry type %s not standard. Not considered.", entry_type)
        return None
    if not entry.fields:
        return None
    first = {}
    for field in entry.fields:
        first.setdefault(field.key.lower(), field.value)
    order = dict.fromkeys(field.key.lower() for field in reversed(entry.fields))
    order.pop("file", None)
    record = {key: _decoded_field(key, _value(first[key], strings, mask)) for key in order}
    record["ENTRYTYPE"] = entry_type
    record["ID"] = entry.key
    if "file" in first:
        record["file"] = _decoded_file(_value(first["file"], strings, mask))
    return record


def earlier_spelling(citekey: str) -> str | None:
    """The spelling earlier versions stored this key under, decoded like a field value; None when
    that is the key itself or could not name a file.
    """
    decoded = _decoded(citekey)
    return decoded if decoded != citekey and citekey_problem(decoded) is None else None


def _decoded_file(file_field: str) -> str:
    r"""The `file` field is decoded only where it is LaTeX (#964): Zotero writes it raw
    (`bib_escapes` undoes it), Mendeley as LaTeX (`{\_}`).
    """
    if "{\\" not in file_field:
        return file_field
    return _decoded(file_field)


def _decoded_field(key: str, value: str) -> str:
    return _decoded_names(value) if key in ("author", "editor") else _decoded(value)


def _decoded_names(value: str) -> str:
    """A wholly braced name keeps its braces, or decoding would turn a corporate author into several
    people. A field with no such name decodes whole, exactly as before.
    """
    names, truncated = bib_names.split_authors(value)
    if not any(bib_names.is_braced(name) for name in names):
        return _decoded(value)
    decoded = [f"{{{_decoded(n)}}}" if bib_names.is_braced(n) else _decoded(n) for n in names]
    return " and ".join(decoded + ["others"] * truncated)


def _decoded(value: str) -> str:
    r"""As written when 1.x's decoder raises, which it does with `TypeError` on `\;` (#964)."""
    try:
        return bib_latex.latex_to_unicode(value)
    except TypeError:
        return value


def _value(raw: str, strings: dict[str, str], mask: _Masks) -> str:
    value = "".join(_part(part, strings) for part in _parts(raw))
    return value.replace(mask.backslash, "\\").replace(mask.at, "@")


def _part(part: str, strings: dict[str, str]) -> str:
    if part[:1] in ("{", '"') and len(part) > 1:
        return _cleaned(part[1:-1])
    return strings.get(part.lower(), part)


def _cleaned(text: str) -> str:
    if text.endswith("\r\n"):
        text = text[:-2]
    elif text.endswith("\n"):
        text = text[:-1]
    return _SPACES_AFTER_NEWLINE.sub("\n", text)


def _parts(raw: str) -> list[str]:
    """A quote inside braces does not open a quoted string, and a brace inside quotes still nests:
    BibTeX's own rules.
    """
    parts, depth, quoted, start = [], 0, False, 0
    for i, char in enumerate(raw):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == '"' and depth == 0:
            quoted = not quoted
        elif char == "#" and depth == 0 and not quoted:
            parts.append(raw[start:i])
            start = i + 1
    parts.append(raw[start:])
    return [part.strip() for part in parts if part.strip()]
