"""Which of a draft's kept evidence a request may use, and what of it supports a rewrite."""

import re
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core.citekey_safety import citekey_pattern
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._citekeys import evidence_blocks
from chitragupta.core.draft.dossier._evidence_check import fields, quotes

# What one prompt is sent, in UTF-8 bytes.
MAX_EVIDENCE = 24_576

_WORD = re.compile(r"\w+")


class Kept(NamedTuple):
    """`blocks` is what is sent, citable papers only; `total` is how many the dossier holds."""

    blocks: dict[str, str]
    total: int


class Support(TypedDict):
    citekey: str
    kind: Literal["quote", "claim"]
    text: str


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.casefold()))


def kept_keys(draft: Path) -> frozenset[str]:
    """The papers `evidence.md` keeps, however long it is."""
    return frozenset(evidence_blocks(dossier_dir(draft)).keys() & citation_gate.citable()[0])


def kept_for(draft: Path, sentence: str, cited: set[str]) -> Kept:
    held = evidence_blocks(dossier_dir(draft))
    citable, wanted = citation_gate.citable()[0], _words(sentence)
    order = sorted(
        (key for key in held if key in citable),
        key=lambda key: (key not in cited, -len(wanted & _words(held[key]))),
    )
    blocks: dict[str, str] = {}
    left = MAX_EVIDENCE
    for key in order:
        block = held[key].rstrip()
        size = len(block.encode("utf-8"))
        if size <= left:
            blocks[key] = block
            left -= size
    return Kept(blocks, len(held))


def _cites(text: str) -> list[str]:
    read = citation_gate.extract_citekeys_from_line
    places = {
        key: citekey_pattern(key).search(text) for key in (*read(text), *read(text, latex=True))
    }
    return sorted(places, key=lambda key: found.start() if (found := places[key]) else len(text))


def _support(citekey: str, block: str) -> Support | None:
    quoted, claim = quotes(block), fields(block).get("claim")
    if quoted:
        return Support(citekey=citekey, kind="quote", text=quoted[0])
    return Support(citekey=citekey, kind="claim", text=claim) if claim else None


def support_of(kept: Kept, before: str, after: str) -> list[Support]:
    had = _cites(before)
    new = [key for key in _cites(after) if key in kept.blocks and key not in had]
    found = (_support(key, kept.blocks[key]) for key in new)
    return [each for each in found if each]
