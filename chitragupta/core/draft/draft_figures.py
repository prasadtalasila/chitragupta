"""A paper's figures as a reading aid: `python -m chitragupta.draft figures <citekey>`. A source
figure is never put in a draft.

`content/docling/` is read as a path, never through `chitragupta.enrich`, which would drag the
optional stack into drafting.
"""

import json
import re
from pathlib import Path
from typing import NotRequired, TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import config, results
from chitragupta.core.corpus import ledger
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.draft._figure_places import places
from chitragupta.core.corpus.passages import source_passages
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, OutsideProject, UsageRefused


def not_enriched(citekey: str) -> str:
    return (
        f"no figure index for {citekey} -- the enrichment layer's docling stage "
        f"has not run for it. `{prog_for('enrich')} --stages docling` "
        "writes one (and needs [enrich].docling_images on)."
    )


class FigureIndexError(OutsideProject, ValueError):
    """Raised, not skipped or rewritten: a tampered index could offer any host file as a figure."""


def _image_path(name: str, citekey: str) -> str:
    """Where it lands is the rule, not its shape. Resolution errors and symlink loops are
    refusals.
    """
    path = config.DOCLING_DIR / name
    try:
        inside = config.resolves_inside(path, config.DOCLING_DIR)
    except (OSError, ValueError):
        inside = False
    if not inside:
        raise FigureIndexError(
            f"{citekey}.figures.json names the image {name!r}, which lands outside "
            f"{config.DOCLING_DIR}. The index is not what the enrichment layer "
            f"wrote; re-run `{prog_for('enrich')} --stages docling` for "
            f"{citekey} rather than trusting it."
        )
    return str(path)


_SHAPE = {"page": int, "caption": str, "image": str, "bbox": list}


def _records(index: Path, citekey: str) -> list:
    try:
        records = json.loads(index.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _damaged(index, citekey, f"is not readable JSON ({exc})") from exc
    if not isinstance(records, list) or not all(_well_formed(record) for record in records):
        raise _damaged(index, citekey, "is not a list of figure records")
    return records


def _well_formed(record: object) -> bool:
    if not isinstance(record, dict) or not isinstance(record.get("cite"), str):
        return False
    return all(
        record.get(key) is None
        or (isinstance(record[key], kind) and not isinstance(record[key], bool))
        for key, kind in _SHAPE.items()
    )


def _damaged(index: Path, citekey: str, what: str) -> FigureIndexError:
    return FigureIndexError(
        f"{index.name} {what}. Re-run `{prog_for('enrich')} --stages docling` for "
        f"{citekey} to write it again."
    )


class FigureRecord(TypedDict):
    page: int | None
    caption: str | None
    cite: str
    image: str | None
    # An index written by an older docling stage has no `bbox`.
    bbox: NotRequired[list[float] | None]
    image_path: str | None
    citekey: NotRequired[str]
    # With a citekey: the index of the `draft paper` passage this figure comes before; the passage
    # count means after the last. None when the paper has no passages.
    before: NotRequired[int | None]


def figures(citekey: str) -> "tuple[list[FigureRecord] | None, str | None]":
    """`(records, None)`, or `(None, reason)` when no index exists: "no figures" (`[]`) and "not
    enriched yet" stay distinct. Raises `KeyError` for a citekey not in the ledger,
    `FigureIndexError` for an untrustworthy index.
    """
    with ledger.reading() as con:
        row = con.execute("SELECT title FROM items WHERE citekey = ?", (citekey,)).fetchone()
    if row is None:
        raise KeyError(f"{citekey} is not in the ledger")

    index = citekey_path(config.DOCLING_DIR, citekey, ".figures.json")
    if not index.exists():
        return None, not_enriched(citekey)

    records = _records(index, citekey)
    for record in records:
        name = record.get("image")
        record["image_path"] = _image_path(name, citekey) if name else None
    return records, None


class FiguresPayload(Envelope, results.Noted):
    citekey: str | None
    figures: list[FigureRecord] | None  # None: no figure index yet
    reason: str | None
    draft: str | None
    section: str | None
    unmatched: list[str]


INVOCATION = Invocation(
    "draft figures",
    Positional("citekey"),
    Option("draft", "--draft", kind="path"),
    Option("section", "--section"),
)


def _place(citekey: str, records: list[FigureRecord]) -> None:
    with ledger.reading() as con:
        found, _reason = source_passages(con, citekey)
    markdown = citekey_path(config.DOCLING_DIR, citekey, ".md")
    text = markdown.read_text(encoding="utf-8", errors="replace") if markdown.is_file() else ""
    before = places(records, text, found) if found else [None] * len(records)
    for record, index in zip(records, before):
        record["before"] = index


def _collapsed(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _section_figures(draft: str, section: str) -> tuple[list[FigureRecord], list[str]]:
    """Also returns the cites no indexed record carries."""
    from chitragupta.core.draft.dossier import dossier_dir
    from chitragupta.core.draft.dossier._citekeys import evidence_blocks
    from chitragupta.core.draft.dossier._evidence_check import figure_fields

    found: list[FigureRecord] = []
    unmatched: list[str] = []
    for citekey, block in evidence_blocks(dossier_dir(Path(draft))).items():
        cites = [cite for name, cite in figure_fields(block) if _collapsed(name) == section]
        if not cites:
            continue
        try:
            records, _reason = figures(citekey)
        except KeyError:
            records = None
        by_cite = {record["cite"]: record for record in records or []}
        for cite in cites:
            if cite in by_cite:
                found.append(FigureRecord(**by_cite[cite], citekey=citekey))
            else:
                unmatched.append(cite)
    return found, unmatched


@results.command(INVOCATION)
def build_figures(
    citekey: str | None = None, *, draft: str | None = None, section: str | None = None
) -> FiguresPayload:
    """No index and no figures are answers, never refusals."""
    if (citekey is None) == (draft is None and section is None) or (draft is None) != (
        section is None
    ):
        raise UsageRefused("give a citekey, or --draft and --section together")
    if citekey is None:
        records, unmatched = _section_figures(draft, _collapsed(section))
        return FiguresPayload(
            citekey=None,
            figures=records,
            reason=None,
            draft=draft,
            section=section,
            unmatched=unmatched,
        )
    try:
        records, reason = figures(citekey)
    except KeyError as exc:
        raise NotFound(exc.args[0]) from exc
    if records:
        _place(citekey, records)
    return FiguresPayload(
        citekey=citekey, figures=records, reason=reason, draft=None, section=None, unmatched=[]
    )
