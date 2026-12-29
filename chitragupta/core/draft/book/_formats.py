"""Step 9: each chapter's Markdown and Word by the standalone render. A chapter whose inputs are
unchanged is left as it is.
"""

import hashlib
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import unit as units
from chitragupta.core.draft.citation_gate import extract_citekeys_for
from chitragupta.core.draft.book._context import Context, Outcome
from chitragupta.core.draft.book._plan import Entry
from chitragupta.core.draft.render import render_draft
from chitragupta.core.draft.render_output._request import RenderRequest
from chitragupta.core.draft.render_output._assets import _local_image_refs
from chitragupta.core.draft.render_output._figures import _figure_refs, _resolve_sibling
from chitragupta.core.draft.render_output._math import mapping_text
from chitragupta.core.envelope import version
from chitragupta.core.refusals import Refusal

FOLDER = "formats"
FORMATS = ("md", "docx")


def _cited_rows(draft: Path, text: str) -> str:
    """What a chapter's reference list is printed from. A draft citing nothing never opens the
    ledger, so a book with no ledger still assembles.
    """
    citekeys = sorted({key for _, key in extract_citekeys_for(draft, text)})
    if not citekeys:
        return ""
    try:
        with ledger.reading() as con, ledger.unreadable_refused():
            rows = ledger.rows_for_citekeys(con, "citekey, title, year, bib_fields", citekeys)
    except ledger.NoLedger:
        return "no ledger"
    return repr(sorted(rows))


def _stamp(path: Path) -> str:
    """Size and mtime: a `touch` re-renders, which is the cheap side to err on."""
    if not path.is_file():
        return ""
    stat = path.stat()
    return f"{stat.st_size}:{stat.st_mtime_ns}"


def _images(draft: Path, text: str) -> list[str]:
    found = []
    for ref in _local_image_refs(text):
        image = _resolve_sibling(draft.parent, ref)
        found.append(hashlib.sha256(image.read_bytes()).hexdigest() if image else "")
    return found


def inputs_digest(draft: Path) -> str:
    text = draft.read_text(encoding="utf-8")
    parts = [version(), text, mapping_text(draft), _cited_rows(draft, text)]
    parts += [_stamp(config.BIB_FILE_PATH), _stamp(config.CSL_STYLE_PATH), *_images(draft, text)]
    for ref in _figure_refs(text):
        base = draft.parent / Path(ref).with_suffix("")
        parts += [
            figure.read_text(encoding="utf-8") if figure.is_file() else ""
            for figure in (base.with_suffix(".tex"), base.with_suffix(".txt"))
        ]
    return hashlib.sha256("\0".join(parts).encode("utf-8")).hexdigest()[:16]


def _current(ctx: Context, entry: Entry, digest: str) -> bool:
    before = next(
        (each for each in (ctx.previous or {}).get("chapters", []) if each["id"] == entry.unit),
        None,
    )
    return (
        before is not None
        and before.get("rendered") == digest
        and all((ctx.folder / FOLDER / f"{entry.unit}.{fmt}").is_file() for fmt in FORMATS)
    )


def _render(ctx: Context, entry: Entry) -> list[str]:
    draft = units.draft_path(ctx.book, entry.unit)
    problems = []
    for fmt in FORMATS:
        try:
            render_draft(RenderRequest(str(draft), fmt, output_dir=str(ctx.folder / FOLDER)))
            ctx.chapters[entry.unit][fmt] = f"{FOLDER}/{entry.unit}.{fmt}"
        except Refusal as exc:
            problems.append(f"{entry.unit}.{fmt}: {str(exc).splitlines()[0]}")
    if not problems:
        ctx.chapters[entry.unit]["rendered"] = ctx.chapters[entry.unit]["inputs"]
    return problems


def formats(ctx: Context) -> Outcome:
    (ctx.folder / FOLDER).mkdir(exist_ok=True)
    problems, kept, failed = [], 0, 0
    for entry in ctx.plan.units:
        digest = ctx.chapters[entry.unit]["inputs"]
        if _current(ctx, entry, digest):
            kept += 1
            ctx.chapters[entry.unit].update(
                md=f"{FOLDER}/{entry.unit}.md", docx=f"{FOLDER}/{entry.unit}.docx"
            )
        else:
            found = _render(ctx, entry)
            problems += found
            failed += bool(found)
    total = len(ctx.plan.units)
    summary = (
        f"{total - failed - kept} rendered, {kept} unchanged since the last assembly, "
        f"{failed} failed"
    )
    return Outcome("warn" if problems else "ok", summary, problems)
