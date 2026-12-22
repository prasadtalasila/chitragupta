"""The network's papers, the corpus ones joined to the ledger."""

import json
from collections import defaultdict
from collections.abc import Collection, Mapping
from typing import Literal, TypedDict

from chitragupta.core.corpus import bib_names, ledger
from chitragupta.core.corpus.citations._gexf import TYPED, Network, Value
from chitragupta.core.corpus.dedup import bare_doi

Scalar = str | int | float | bool

# The importer's way of writing a list.
SEPARATOR = "; "


class Paper(TypedDict):
    id: str
    name: str
    kind: Literal["corpus", "external"]
    in_ledger: bool
    title: str | None
    authors: list[str]
    venue: str | None
    values: dict[str, Scalar | list[str]]  # by field name; an unknown value has no key


def items(value: Scalar | list[str]) -> list[str]:
    return value if isinstance(value, list) else [str(value)]


def papers_of(network: Network) -> dict[str, Paper]:
    known = _ledger_text()
    counts = _counts(network)
    texts = {name for name, declared in network.attributes.items() if declared not in TYPED}
    return {
        name: _paper(network, name, counts[name], known.get(name), texts) for name in network.nodes
    }


def _split(text: str) -> list[str]:
    return [item for item in text.split(SEPARATOR) if item]


def _counts(network: Network) -> dict[str, dict[str, int]]:
    cites: dict[str, set[str]] = defaultdict(set)
    cited_by: dict[str, set[str]] = defaultdict(set)
    corpus = {name for name, node in network.nodes.items() if node["kind"] == "corpus"}
    for citing, cited in network.edges:
        if cited in corpus:
            cites[citing].add(cited)
        if citing in corpus:
            cited_by[cited].add(citing)
    return {
        name: {
            "corpus_links": len(cites[name]) + len(cited_by[name]),
            "corpus_cites": len(cites[name]),
            "corpus_cited_by": len(cited_by[name]),
        }
        for name in network.nodes
    }


def _ledger_text() -> dict[str, dict[str, str]]:
    """Each citekey's known title, authors, venue and DOI; nothing without a ledger."""
    try:
        with ledger.unreadable_refused(), ledger.reading() as con:
            rows = con.execute("SELECT citekey, title, doi, bib_fields FROM items").fetchall()
    except ledger.UnreadableLedger:
        raise
    except ledger.NoLedger:
        return {}
    return {citekey: _text(title, doi, _fields(fields)) for citekey, title, doi, fields in rows}


def _fields(raw: str | None) -> dict[str, str]:
    try:
        found = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _text(title: str | None, doi: str | None, fields: Mapping[str, str]) -> dict[str, str]:
    names, _truncated = bib_names.split_authors(fields.get("author", ""))
    text = {
        "title": title,
        "authors": SEPARATOR.join(bib_names.full_name(name) for name in names),
        "venue": fields.get("journal") or fields.get("journaltitle") or fields.get("booktitle"),
        "doi": bare_doi(doi or ""),
    }
    return {name: value for name, value in text.items() if value}


def _paper(
    network: Network,
    name: str,
    counts: Mapping[str, int],
    known: Mapping[str, str] | None,
    texts: Collection[str],
) -> Paper:
    node = network.nodes[name]
    if node["kind"] != "corpus":
        known = None
    shown = {**node, **(known or {})}
    title, venue = shown.get("title"), shown.get("venue")
    return {
        "id": name,
        "name": network.labels[name],
        "kind": node["kind"],
        "in_ledger": known is not None,
        "title": None if title is None else str(title),
        "authors": _split(str(shown.get("authors", ""))),
        "venue": None if venue is None else str(venue),
        "values": _values(node, known or {}, counts, texts),
    }


def _values(
    node: Mapping[str, Value],
    known: Mapping[str, str],
    counts: Mapping[str, int],
    texts: Collection[str],
) -> dict[str, Scalar | list[str]]:
    # Text in an attribute the file types as a number would break its range.
    filled = {**node, **{name: value for name, value in known.items() if name in texts}}
    values = {
        name: _split(value) if isinstance(value, str) and SEPARATOR in value else value
        for name, value in filled.items()
    }
    # Twice: the first gives our three their place, the second their value.
    return {**counts, **values, **counts}
