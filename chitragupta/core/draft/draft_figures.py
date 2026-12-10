"""What a paper's figures are, for a drafting session that wants to
consider one -- `python -m chitragupta.draft figures <citekey>`.

Retrieval reads only parsed text, and a bitmap cannot be text, so figure
indexes had no reader. **Consider, never replicate:** this returns a
caption, page, citation string and path as a reading aid; a source
figure is never put in a draft (docs/CONFIG.md, `docling_images`).
#627's rejection of vision captioning bound the corpus layer, not this.

`content/docling/` is read as a path, never through `chitragupta.enrich`,
which would drag the optional stack into drafting; a test asserts the
import stays absent.
"""

import json
import re
from pathlib import Path
from typing import NotRequired, TypedDict

from chitragupta.core import config, results
from chitragupta.core.corpus import ledger
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, OutsideProject, UsageRefused

# Names the stage: a full `python -m chitragupta.enrich` is a much longer
# answer to "why can't I see the figures".
_NOT_ENRICHED = (
    "no figure index for {citekey} -- the enrichment layer's docling stage "
    "has not run for it. `python -m chitragupta.enrich --stages docling` "
    "writes one (and needs [enrich].docling_images on)."
)


class FigureIndexError(OutsideProject, ValueError):
    """A figure index names an image outside `content/docling/`.

    Raised, not skipped or rewritten (issue 875): a tampered index once
    offered any host file as a figure. Refusing says the index is not
    what enrich wrote; the remedy is re-running the docling stage.
    """


def _image_path(name: str, citekey: str) -> str:
    """`name` joined under `content/docling/`, once it is certain it
    lands there.

    Where it lands is the rule, not its shape (real names have two
    components). Resolution errors and symlink loops are refusals.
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
            f"wrote; re-run `python -m chitragupta.enrich --stages docling` for "
            f"{citekey} rather than trusting it."
        )
    return str(path)


class FigureRecord(TypedDict):
    page: int | None
    caption: str | None
    cite: str
    image: str | None
    # An index the docling stage wrote before #657 has no `bbox`.
    bbox: NotRequired[list[float] | None]
    image_path: str | None
    # Set in the section mode, which gathers figures across papers.
    citekey: NotRequired[str]


def figures(citekey: str) -> "tuple[list[FigureRecord] | None, str | None]":
    """`(records, None)` for a citekey whose figure index exists, or
    `(None, reason)` for one whose does not.

    "No figures" (`[]`) and "not enriched yet" ask different things of
    the reader, so they stay distinct. Raises `KeyError` for a citekey not
    in the ledger, and `FigureIndexError` for an untrustworthy index.
    Each record gains `image_path`, since the stored name is relative to
    the `.md`'s directory.
    """
    with ledger.reading() as con:
        row = con.execute("SELECT title FROM items WHERE citekey = ?", (citekey,)).fetchone()
    if row is None:
        raise KeyError(f"{citekey} is not in the ledger")

    index = citekey_path(config.DOCLING_DIR, citekey, ".figures.json")
    if not index.exists():
        return None, _NOT_ENRICHED.format(citekey=citekey)

    records = json.loads(index.read_text(encoding="utf-8"))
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


def _collapsed(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _section_figures(draft: str, section: str) -> tuple[list[FigureRecord], list[str]]:
    """The figures `draft`'s kept evidence names under `section`, and the
    cites no indexed record carries."""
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
    """One paper's figures by `citekey`, or by `draft` and `section` the
    figures that section's kept evidence names. No index and no figures
    are answers, never refusals; a citekey the ledger lacks raises
    `NotFound`, an untrustworthy index `FigureIndexError`, and anything
    but exactly one mode `UsageRefused`."""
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
        raise NotFound(str(exc)) from exc
    return FiguresPayload(
        citekey=citekey, figures=records, reason=reason, draft=None, section=None, unmatched=[]
    )


# No `__main__` block: `python -m chitragupta.draft figures` is the entry
# (docs/ARCHITECTURE.md; tests/cli/draft/test_draft_entrypoint.py).
