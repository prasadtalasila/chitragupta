"""Which papers a style is learnt from: the choices resolved to citekeys, the label `style.md`
keeps for them, and that label read back.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from chitragupta.core import collection_filter
from chitragupta.core.citekey_safety import citekey_problem
from chitragupta.core.corpus import bib_collections, ledger
from chitragupta.core.draft.dossier._style_doc import StyleDoc, StyleError
from chitragupta.core.ledger_citable import PARSED
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import UsageRefused

Specs = str | Sequence[str]

CITEKEYS = "citekeys"
_COLLECTION = re.compile(r'^collection\s+"?(.+?)"?$')
_QUOTED = r'collection "(?:[^"\\]|\\["\\])+"'
_ONE = re.compile(_QUOTED)
_MIX = re.compile(rf"{_QUOTED}(?:, {_QUOTED})*(?: and (?:{_QUOTED}|(?P<papers>\d+) papers?))?")
_RAW = re.compile(r'collection "(.*)"')
_NO_COLLECTION = (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection)


class StyleCollection(TypedDict):
    """`slug` is None when the ledger no longer has one collection of this name."""

    name: str
    slug: str | None


class StyleChosen(TypedDict):
    """What the style was learnt from, as chosen. `papers` holds those given one by one, and is
    None when `style.md` does not say which they were.
    """

    collections: list[StyleCollection]
    papers: list[str] | None


@dataclass(frozen=True)
class Chosen:
    label: str
    papers: list[str]
    # Named one by one; kept apart only where the label cannot say it.
    single: list[str]


def as_list(specs: Specs) -> list[str]:
    return [specs] if isinstance(specs, str) else list(specs)


def joined(parts: list[str]) -> str:
    *head, last = parts
    return f"{', '.join(head)} and {last}" if head else last


def spelled(specs: Specs) -> str:
    """The choices as given, for a sentence."""
    return joined(as_list(specs))


def read_back(label: str) -> tuple[list[str], int] | None:
    """The collections a label names and how many single papers; None for another shape."""
    mix = _MIX.fullmatch(label)
    if mix:
        quoted = [found[len('collection "') : -1] for found in _ONE.findall(label)]
        return [re.sub(r"\\(.)", r"\1", name) for name in quoted], int(mix["papers"] or 0)
    raw = _RAW.fullmatch(label)
    return ([raw.group(1)], 0) if raw else None


def label_of(names: list[str], single: int) -> str:
    """One collection is written as earlier releases do, unless that would read as a mix."""
    names = [" ".join(name.splitlines()) for name in names]
    if not names:
        return CITEKEYS
    raw = f'collection "{names[0]}"'
    if len(names) == 1 and not single and read_back(raw) == (names, 0):
        return raw
    parts = ['collection "' + re.sub(r'(["\\])', r"\\\1", name) + '"' for name in names]
    if single:
        parts.append(f"{single} paper{'' if single == 1 else 's'}")
    return joined(parts)


def _named(con, name: str, slug: str | None) -> str:
    """The collection's own name for one chosen by its slug."""
    return collection_filter.display_of(con, slug) if slug and name == slug else name


def _unusable(con, keys: list[str]) -> list[str]:
    said, missing, unparsed = [], [], []
    for key in keys:
        problem = citekey_problem(key)
        if problem:
            said.append(f"{key!r} cannot be an example paper: {problem}.")
            continue
        row = con.execute("SELECT status FROM items WHERE citekey = ?", (key,)).fetchone()
        if row is None:
            missing.append(key)
        elif row[0] != PARSED:
            unparsed.append(key)
    for found, one, many in (
        (missing, "is not in the ledger", "are not in the ledger"),
        (unparsed, "has no parsed text yet", "have no parsed text yet"),
    ):
        if found:
            verb = one if len(found) == 1 else many
            said.append(f"{', '.join(found)} {verb} -- run `{prog_for('corpus')} sync`.")
    return said


def _called(con, names: dict[str, str], single: set[str]) -> list[str]:
    """A source given alone keeps the words it was given in."""
    if len(names) == 1 and not single:
        return list(names.values())
    return [_named(con, name, slug) for slug, name in names.items()]


def choose(con, specs: Specs) -> Chosen:
    """Every choice and key is checked before anything is measured, and every bad one named."""
    names: dict[str, str] = {}
    papers: set[str] = set()
    single: set[str] = set()
    unknown, empty = [], []
    for spec in as_list(specs) or [""]:
        collection = _COLLECTION.match(spec.strip())
        if collection:
            name = collection.group(1)
            try:
                slug = collection_filter.slug_for(con, name)
            except _NO_COLLECTION as exc:
                unknown += collection_filter.refusal(exc)
                continue
            names.setdefault(slug, name)
            keys = collection_filter.members(con, ledger.all_items(con), slug) or set()
        else:
            keys = {key.strip() for key in spec.split(",") if key.strip()}
            single |= keys
        if not keys:
            empty.append(f"{spec!r} names no papers to measure.")
        papers |= keys
    refused = [*unknown, *empty, *_unusable(con, sorted(papers))]
    if refused:
        raise (UsageRefused if unknown else StyleError)("\n".join(refused))
    label = label_of(_called(con, names, single), len(single))
    return Chosen(label, sorted(papers), sorted(single) if names else [])


def resolve_papers(con, specs: Specs) -> tuple[str, list[str]]:
    """`(source label, sorted citekeys)`."""
    found = choose(con, specs)
    return found.label, found.papers


def _slug(con, name: str) -> str | None:
    try:
        return collection_filter.slug_for(con, name)
    except _NO_COLLECTION:
        return None


def chosen_of(con, doc: StyleDoc) -> StyleChosen:
    if doc.source == CITEKEYS:
        return StyleChosen(collections=[], papers=doc.papers)
    found = read_back(doc.source)
    if found is None:
        return StyleChosen(collections=[], papers=None)
    names, count = found
    told = len(doc.single) == count and set(doc.single) <= set(doc.papers)
    return StyleChosen(
        collections=[
            StyleCollection(name=_named(con, name, slug), slug=slug)
            for name, slug in ((name, _slug(con, name)) for name in names)
        ],
        papers=doc.single if told else None,
    )
