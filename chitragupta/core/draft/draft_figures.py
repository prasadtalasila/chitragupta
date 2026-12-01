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
from typing import NotRequired, TypedDict

from chitragupta.core import config, results
from chitragupta.core.corpus import ledger
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound, OutsideProject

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
    citekey: str
    figures: list[FigureRecord] | None  # None: no figure index yet
    reason: str | None


INVOCATION = Invocation("draft figures", Positional("citekey"))


@results.command(INVOCATION)
def build_figures(citekey: str) -> FiguresPayload:
    """No index and no figures are answers, never refusals; a citekey the
    ledger lacks raises `NotFound`, an untrustworthy index `FigureIndexError`."""
    try:
        records, reason = figures(citekey)
    except KeyError as exc:
        raise NotFound(str(exc)) from exc
    return FiguresPayload(citekey=citekey, figures=records, reason=reason)


# No `__main__` block: `python -m chitragupta.draft figures` is the entry
# (docs/ARCHITECTURE.md; tests/cli/draft/test_draft_entrypoint.py).
