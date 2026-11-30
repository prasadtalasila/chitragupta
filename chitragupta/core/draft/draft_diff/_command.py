"""`draft diff`'s builder: the change report, filed, then the redline.

The report is written before any PDF work, so a failed redline still
leaves `<stem>.diff.md` and `.diff.json`, and leaves as a `REPORT` event
before it. The review directory rule is restated, not imported: the
drafting layer does not reach into the review layer. Each redline side
is still gated by `render()` (plans/1194-draft-diff.md, decision 14).
"""

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from chitragupta.core import config, events, results
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate, render_output
from chitragupta.core.draft.dossier import REVISIONS_MD, dossier_dir
from chitragupta.core.draft.dossier._versions import resolve
from chitragupta.core.draft.draft_diff import _redline
from chitragupta.core.draft.draft_diff._compare import ChangeReport, compare
from chitragupta.core.draft.draft_diff._report import DiffReport, to_json, to_markdown
from chitragupta.core.draft.draft_diff._revlog import attach, entries, hand_edited
from chitragupta.core.draft.draft_diff._sides import key_status, prepare
from chitragupta.core.draft.draft_diff._views import (
    VersionView,
    from_draft,
    from_file,
    from_snapshot,
)
from chitragupta.core.draft.render_output._gate import UngatedDraft
from chitragupta.core.draft.render_output._math import MathMappingError
from chitragupta.core.draft.render_output._math import mapping_path as math_mapping_path
from chitragupta.core.draft.render_output._tex_preview import preamble_file
from chitragupta.core.envelope import Envelope, enveloped
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import Refusal

REPORT = "diff_report"
REDLINE = "diff_redline"

_STILL_CITABLE = "still citable"


class DiffRefused(Refusal):
    """A diff this command will not make, or a redline that failed."""


class DiffPayload(Envelope, DiffReport, results.Noted):
    redline: str | None  # the redline PDF, under --format pdf with changes


INVOCATION = Invocation(
    "draft diff",
    Positional("draft", kind="path"),
    Option("against", "--against"),
    Option("output_format", "--format", default="md"),
)


def _review_dir(draft: Path) -> Path:
    """`content/review/<topic>/` for `draft`, which must be under `content/drafts/`."""
    if not draft.is_file():
        raise DiffRefused(f"No such draft: {draft}")
    mirrored = config.mirrored_dir(draft, config.DRAFTS_DIR, config.REVIEW_DIR)
    if mirrored is None:
        raise DiffRefused(
            f"{draft} is not under {config.DRAFTS_DIR}; a diff compares a draft "
            "with its own snapshots, which only a draft there has."
        )
    # The topic directory may be a symlink out of the tree.
    return config.require_inside_content(mirrored, "review directory")


def _baseline(draft: Path, ref: str | None) -> VersionView:
    """The version `ref` names; an existing file wins over a snapshot ref."""
    if ref is not None and Path(ref).is_file():
        return from_file(Path(ref))
    return from_snapshot(resolve(draft, ref))


def _key_status(draft: Path, old: VersionView, new: VersionView) -> Callable[[str], str]:
    """Each key's standing now, read from the ledger only if either side
    cites one, so a citation-free draft diffs before the first sync."""
    if not any(citation_gate.extract_citekeys_for(draft, v.text) for v in (old, new)):
        # Never consulted: neither side has a key to ask about.
        return lambda key: _STILL_CITABLE
    with ledger.reading() as con:
        return key_status(con)


def _report(
    draft: Path, old: VersionView, new: VersionView
) -> "tuple[ChangeReport, Callable[[str], str]]":
    """The change report, its log entries, hand-edit flag and key-status
    function."""
    status = _key_status(draft, old, new)
    report = compare(old, new, status)
    revisions = dossier_dir(draft) / REVISIONS_MD
    log = entries(revisions.read_text(encoding="utf-8")) if revisions.is_file() else []
    attach(report, log, old.date)
    report.hand_edits = hand_edited(draft)
    return report, status


def _write_report(
    report: ChangeReport, review_dir: Path, stem: str, envelope: Envelope, notes: list[str]
) -> dict:
    """The filed `.diff.json`: the envelope, the report, the notes so far."""
    # The stem is an existing draft's, so it names no other directory.
    name = f"{stem}.diff"
    review_dir.mkdir(parents=True, exist_ok=True)
    (review_dir / f"{name}.md").write_text(to_markdown(report), encoding="utf-8")
    filed = results.noted(enveloped(envelope, to_json(report)), notes)
    body = json.dumps(filed, indent=2, ensure_ascii=False) + "\n"
    (review_dir / f"{name}.json").write_text(body, encoding="utf-8")
    # A redline from an earlier run is stale against this report.
    for suffix in (".pdf", ".tex"):
        (review_dir / f"{name}{suffix}").unlink(missing_ok=True)
    return filed


def _redline_pdf(
    report: ChangeReport, status: Callable[[str], str], review_dir: Path, draft: Path
) -> Path:
    stem = draft.stem
    name = f"{stem}.diff"
    work = review_dir / name
    # Exactly the gate's test, so the old side loses only refused citations.
    old_src, new_src = prepare(
        report.old, report.new, work, lambda key: status(key) == _STILL_CITABLE, stem
    )
    # No `math.md` mirrors into the review directory, so both sides take
    # the draft's own; figures show as they are now (decision 12).
    mapping = math_mapping_path(draft)
    # And the draft's preamble, which a `.tex` preview loads beside it (#1164).
    preamble = preamble_file(draft)
    for src in (old_src, new_src) if preamble else ():
        shutil.copyfile(preamble, src.with_name(f"{src.stem}.preamble.tex"))
    old_tex, new_tex = (
        render_output.render(
            str(src),
            output_format="tex",
            output_dir=work / side,
            defer_citations=True,
            math_mapping_path=mapping,
        )
        for src, side in ((old_src, "old-tex"), (new_src, "new-tex"))
    )
    return _redline.redline(old_tex, new_tex, report, review_dir, stem)


def _redlined(
    report: ChangeReport, status: Callable[[str], str], review_dir: Path, draft: Path
) -> str:
    try:
        pdf = _redline_pdf(report, status, review_dir, draft)
    except (
        UngatedDraft,
        MathMappingError,
        _redline.RedlineFailed,
        subprocess.CalledProcessError,
    ) as exc:
        raise DiffRefused(str(exc)) from exc
    events.emit({"kind": REDLINE, "redline": str(pdf)})
    return str(pdf)


@results.command(INVOCATION.verb, INVOCATION.command)
def build_diff(
    draft: str,
    against: str | None = None,
    output_format: str = "md",
    *,
    envelope: Envelope,
    notes: list[str],
) -> DiffPayload:
    """Raises `DiffRefused`, `VersionError`, `DossierError`, `OutsideContentDir`
    and render's `MissingBinary`; `NoLedger` for a cited draft with no ledger."""
    path = Path(draft)
    review_dir = _review_dir(path)
    old, new = _baseline(path, against), from_draft(path)
    if old.suffix != new.suffix:
        raise DiffRefused(
            f"the baseline is {old.suffix}, the draft is {new.suffix}; they cannot be compared"
        )
    report, status = _report(path, old, new)
    # Printed as filed, byte for byte; the returned payload's notes are the whole run's.
    filed = _write_report(report, review_dir, path.stem, envelope, notes)
    events.emit({"kind": REPORT, "report": filed})
    document = {key: value for key, value in filed.items() if key != results.NOTES}
    redline = None
    if report.has_changes and output_format == "pdf":
        redline = _redlined(report, status, review_dir, path)
    return DiffPayload(**document, redline=redline)
