"""Logging a retrieval call against a dossier, and the revision/cost accounting built from that
log.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from chitragupta.core import config, events, results
from chitragupta.core.draft.dossier_files import (
    OUTLINE_MD,
    RETRIEVAL_MD,
    _REVISION_MARKER_MODE,
    dossier_dir,
    draft_relpath,
)
from chitragupta.core.journal import refuse_in_flight
from chitragupta.core.draft.dossier._create import _RETRIEVAL_TEMPLATE
from chitragupta.core.draft.dossier._outline import parse
from chitragupta.core.draft.dossier._retrieval_queries import _retrieval_rows
from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.core.draft.dossier.session import run_session
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MARK_REVISION, VersionError
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional


def log_retrieval(
    draft: Path,
    mode: str,
    query: str,
    k: int,
    results: int,
    chars: int,
    collection: str | None = None,
    origin: str | None = None,
    expanded: str | None = None,
    section: str | None = None,
) -> Path:
    """An empty `origin` on old rows is a state of its own, not a default. Without `section`, a
    query `outline.md` declares takes that section's heading. The query is flattened onto one line:
    a pipe or newline would miscount rows.
    **Nothing here ever writes at an offset**, because parallel subagents can log at once: one
    append-mode open, template only when empty, so no writer overwrites another. A duplicate header
    is the accepted failure, since unparsable rows are skipped.
    """
    target = dossier_dir(draft)
    target.mkdir(parents=True, exist_ok=True)
    path = target / RETRIEVAL_MD
    refuse_in_flight("The retrieval log", [path])
    safe_query = " ".join(query.split()).replace("|", "\\|")
    safe_collection = " ".join((collection or "").split()).replace("|", "\\|")
    safe_origin = " ".join((origin or "").split()).replace("|", "\\|")
    safe_expanded = " ".join((expanded or "").split()).replace("|", "\\|")
    named = section or _declared_section(target, query)
    safe_section = " ".join((named or "").split()).replace("|", "\\|")
    # `k1`/`b` come from config, not parameters: they describe the ranker that ran. Appended last,
    # so no index moves.
    row = (
        f"| {date.today().isoformat()} | {mode} | {safe_query} | {k} | {results} | "
        f"{chars} | {safe_collection} | {safe_origin} | {safe_expanded} | "
        f"{config.RETRIEVAL_K1} | {config.RETRIEVAL_B} | {safe_section} |\n"
    )
    with path.open("a", encoding="utf-8") as handle:
        if not handle.tell():
            handle.write(_RETRIEVAL_TEMPLATE)
        handle.write(row)
    return path


def _declared_section(target: Path, query: str) -> str | None:
    outline = target / OUTLINE_MD
    if not outline.is_file():
        return None
    sections = parse(outline.read_text(encoding="utf-8")).sections.values()
    wanted = " ".join(query.split())
    return next((s.heading for s in sections if wanted in s.queries), None)


def mark_revision(draft: Path, label: str = "") -> Path:
    """Rows carry only a date, so same-day revisions would merge without it. Same append-only
    discipline as `log_retrieval`. Also snapshots the draft first; an unreadable store is warned
    about, never allowed to stop the pass.
    """
    refuse_in_flight("The revision marker", [dossier_dir(draft) / RETRIEVAL_MD])
    where = run_session()
    if draft.is_file():
        mark_run(draft, "start", None, where)
        try:
            take(
                draft,
                trigger=MARK_REVISION,
                revision_label=label,
                with_dossier=True,
                records=where is None,
            )
        except VersionError as error:
            events.note(f"[warning] {error}; no snapshot taken")
    return append_revision(draft, label)


def append_revision(draft: Path, label: str) -> Path:
    """The boundary row alone. A caller refuses a log in flight first, before it takes a version."""
    target = dossier_dir(draft)
    target.mkdir(parents=True, exist_ok=True)
    path = target / RETRIEVAL_MD
    safe_label = " ".join(label.split()).replace("|", "\\|")
    row = (
        f"| {date.today().isoformat()} | {_REVISION_MARKER_MODE} | {safe_label} | 0 | 0 | 0 | | |\n"
    )
    with path.open("a", encoding="utf-8") as handle:
        if not handle.tell():
            handle.write(_RETRIEVAL_TEMPLATE)
        handle.write(row)
    return path


@dataclass
class RevisionCost:
    label: str
    calls: int
    chars: int


def retrieval_cost_by_revision(dossier: Path) -> list[RevisionCost]:
    """Per `mark_revision` segment; boundary rows are not counted as calls. Unlabelled markers are
    numbered by marker order, so numbering stays stable when an empty segment is dropped.
    """
    rows = _retrieval_rows(dossier)
    segments: list[RevisionCost] = []
    label = "initial draft"
    marker_index = 0
    calls = chars = 0
    for row in rows:
        if row[1] == _REVISION_MARKER_MODE:
            if calls or chars:
                segments.append(RevisionCost(label, calls, chars))
            marker_index += 1
            # Unescape the pipe `mark_revision` escaped.
            label = row[2].replace("\\|", "|") or f"revision {marker_index}"
            calls = chars = 0
            continue
        calls += 1
        chars += int(row[5])
    if calls or chars:
        segments.append(RevisionCost(label, calls, chars))
    return segments


# Re-exported so callers of `_retrieval.recorded_queries` and its siblings keep working.
# pylint: disable=unused-import,wrong-import-position
from chitragupta.core.draft.dossier._retrieval_queries import (  # noqa: F401,E402
    recorded_queries,
    recorded_queries_with_collection,
    recorded_queries_with_evidence,
    recorded_queries_with_origin,
    recorded_queries_with_section,
)

# pylint: enable=unused-import,wrong-import-position


class DossierMarkRevisionPayload(Envelope, results.Noted):
    path: str
    label: str


MARK_REVISION_COMMAND = Invocation(
    "draft dossier mark-revision",
    Positional("draft", kind="path"),
    Option("label", "--label", default=""),
)


@results.command(MARK_REVISION_COMMAND)
def build_dossier_mark_revision(draft: str, label: str = "") -> DossierMarkRevisionPayload:
    path = mark_revision(Path(draft), label)
    return DossierMarkRevisionPayload(path=draft_relpath(path), label=label)
