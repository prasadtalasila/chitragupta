"""Every check's filed result in one read: a sentence for each, and the findings of the one asked
for. Reads the filed reports and never runs an aid, so it takes no lock and loads no model. Not a
review aid: it files no report.
"""

from pathlib import Path
from typing import TypedDict

from chitragupta.core import results, review
from chitragupta.core.draft import dossier
from chitragupta.core.draft.book._compose import BOOK_MD, BOOK_TEX
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._retrieval import recorded_queries
from chitragupta.core.draft.spec import SpecError, spec_path
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _book_paths, _result_shape, _result_words, _units
from chitragupta.core.review._report_files import ReportFile, filed, report_files
from chitragupta.core.review._result_findings import CheckFinding, findings
from chitragupta.core.review.agenda._identity import section_anchor
from chitragupta.core.review.agenda._sources import _read_aid_json

__all__ = ["CheckFinding", "CheckResult", "ReviewResultsPayload", "build_results"]

CHECKS = (
    "provenance",
    "support",
    "quotation",
    "coverage",
    "verbatim",
    "uncited",
    "synthesis",
    "authorship",
)

SLOW = frozenset({"support", "verbatim"})

NO_SEARCH = (
    "No search is recorded for this draft, so there is nothing to compare its citations with."
)

_FORMATS = ("pdf", "md", "tex", "json")


class CheckResult(TypedDict):
    aid: str
    # What the filed report counted, or why it could not be read; null when never run.
    said: str | None
    # The newer of the report's Markdown and JSON, ISO 8601 UTC.
    modified: str | None
    # The report is older than the draft: it may describe text that is gone.
    stale: bool
    slow: bool
    # Why it cannot run as it is.
    needs: str | None
    # Format to path, for each the report has.
    files: dict[str, str]
    # Empty unless this check was asked for.
    findings: list[CheckFinding]


class ReviewResultsPayload(Envelope, results.Noted):
    draft: str
    checks: list[CheckResult]


# `book assemble` composes these two names and no other; the outline is what makes the folder a
# book's.
def _assembled(draft: Path) -> bool:
    if draft.name not in (BOOK_TEX, BOOK_MD):
        return False
    try:
        return spec_path(_book_paths.drafts_dir_for(draft)).is_file()
    except SpecError:
        return False


def _shown(draft: Path) -> list[str]:
    digest = ["digest"] if _units.genre_of(draft) == "digest" else []
    return [*CHECKS, *digest, *(["union"] if _assembled(draft) else [])]


def _searched(draft: Path) -> bool:
    try:
        return bool(recorded_queries(dossier.dossier_dir(draft)))
    except dossier.DossierError:
        return False


def _files(draft: Path, aid: str) -> dict[str, str]:
    paths = {fmt: review.report_path(draft, aid, fmt) for fmt in _FORMATS}
    return {fmt: draft_relpath(path) for fmt, path in paths.items() if path.is_file()}


def _placed(draft: Path, found: list[CheckFinding], stale: bool) -> list[CheckFinding]:
    """A stale report's lines are of other text, so they name no section of the draft as it is."""
    if stale or all(each["section"] or each["line"] is None for each in found):
        return found
    sections = dossier.sections(draft.read_text(encoding="utf-8"))
    return [
        {**each, "section": each["section"] or section_anchor(sections, each["line"])}
        for each in found
    ]


def _read(
    draft: Path, aid: str, on_disk: bool, asked: bool
) -> tuple[str | None, list[CheckFinding]]:
    source = _read_aid_json(draft, aid)
    if source.reason is not None:
        path = review.report_path(draft, aid, "json")
        reason = source.reason.removeprefix(f"{path}: ")
        return _result_words.UNREAD.format(reason=reason), []
    if source.data is None:
        return (_result_words.NO_DATA if on_disk else None), []
    rows = _result_shape.rows(aid, source.data)
    if rows is None:
        return _result_words.OLDER, []
    said = _result_words.SENTENCES[aid](source.data, rows)
    return said, findings(aid, source.data, rows) if asked else []


def _needs(draft: Path, aid: str, on_disk: bool) -> str | None:
    return NO_SEARCH if aid == "coverage" and not on_disk and not _searched(draft) else None


def _check(draft: Path, aid: str, report: ReportFile | None, asked: bool) -> CheckResult:
    on_disk = report is not None and filed(report)
    said, found = _read(draft, aid, on_disk, asked)
    stale = report is not None and report["stale"]
    return CheckResult(
        aid=aid,
        said=said,
        modified=report["modified"] if report else None,
        stale=stale,
        slow=aid in SLOW,
        needs=_needs(draft, aid, on_disk),
        files=_files(draft, aid) if on_disk else {},
        findings=_placed(draft, found, stale),
    )


INVOCATION = Invocation("review results", Positional("draft", kind="path"), Option("aid", "--aid"))


@results.command(INVOCATION)
def build_results(draft: Path, *, aid: str | None = None) -> ReviewResultsPayload:
    path = review.reviewable(draft)
    shown = _shown(path)
    if aid is not None and aid not in shown:
        raise UsageRefused(f"{path.name} has no {aid} check; it has {', '.join(shown)}.")
    reports = {report["kind"]: report for report in report_files(path)}
    return ReviewResultsPayload(
        draft=draft_relpath(path),
        checks=[_check(path, each, reports.get(each), each == aid) for each in shown],
    )
