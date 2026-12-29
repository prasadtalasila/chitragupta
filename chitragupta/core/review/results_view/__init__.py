"""Every check's filed result in one read: a sentence for each, and the findings of the one asked
for. Reads the filed reports and never runs an aid, so it takes no lock and loads no model. Not a
review aid: it files no report.
"""

from pathlib import Path
from typing import NamedTuple, TypedDict

from chitragupta.core import results, review
from chitragupta.core.draft import dossier
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.book._compose import BOOK_MD, BOOK_TEX
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._retrieval import recorded_queries
from chitragupta.core.draft.spec import SpecError, spec_path
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _book_paths
from chitragupta.core.review import _units
from chitragupta.core.review.results_view import _options, _reader, _shape, _words
from chitragupta.core.review._paths import report_dir, report_name
from chitragupta.core.review._report_files import ReportFile, filed, report_files
from chitragupta.core.review.results_view._authors import CheckAuthor, authors
from chitragupta.core.review.results_view._figure import figures_changed
from chitragupta.core.review.results_view._findings import CheckFinding, findings
from chitragupta.core.review.agenda._identity import section_anchor
from chitragupta.core.review.agenda._sources import _read_aid_json
from chitragupta.core.review.figure_layout import figures_in

__all__ = [
    "CheckAuthor",
    "CheckFinding",
    "CheckResult",
    "OtherReport",
    "ReviewResultsPayload",
    "build_results",
]

CHECKS = (
    "provenance",
    "support",
    "quotation",
    "coverage",
    "verbatim",
    "uncited",
    "synthesis",
    "authorship",
    "reader",
)

SLOW = frozenset({"support", "verbatim", "reader"})

NO_SEARCH = "No search is recorded for this draft, so this check needs a query each time it runs."

_FORMATS = ("pdf", "md", "tex", "json")


class CheckResult(TypedDict):
    aid: str
    # What the filed report counted, or why it could not be read; null when never run.
    said: str | None
    # The newer of the report's Markdown and JSON, ISO 8601 UTC. A reader report's changes with each
    # card's read, whichever of its parts is the oldest.
    modified: str | None
    # When a reader report's oldest part was read, ISO 8601 UTC; null for any other check, and when
    # no time is on record.
    read: str | None
    # The report is older than the draft: it may describe text that is gone. A reader report: the
    # draft, a card or an earlier chapter changed since one of its parts was read.
    stale: bool
    slow: bool
    # Why it cannot run as it is, with a report on file or without one.
    needs: str | None
    # That the filed report was given options a run with the defaults would not repeat.
    chosen: str | None
    # Format to path, for each the report has. A render older than the report is of an earlier run.
    files: dict[str, str]
    # Empty unless this check was asked for.
    findings: list[CheckFinding]
    # Authorship's own rows, each with its counts; empty for another check, or when not asked for.
    authors: list[CheckAuthor]


class OtherReport(TypedDict):
    # The word in the report's file name, such as a retired aid's or a check of another genre's.
    kind: str
    modified: str | None
    stale: bool
    files: dict[str, str]


class ReviewResultsPayload(Envelope, results.Noted):
    draft: str
    checks: list[CheckResult]
    # Filed for this draft by none of its checks. The agenda is not here: it is no single check.
    others: list[OtherReport]


# `book assemble` composes these two names and no other; the outline is what makes the folder a
# book's.
def _assembled(draft: Path) -> bool:
    if draft.name not in (BOOK_TEX, BOOK_MD):
        return False
    try:
        return spec_path(_book_paths.drafts_dir_for(draft)).is_file()
    except SpecError:
        return False


def _shown(draft: Path, on_disk: list[ReportFile]) -> list[str]:
    on_file = any(report["kind"] == "figure" and filed(report) for report in on_disk)
    figure = ["figure"] if on_file or figures_in(draft) else []
    digest = ["digest"] if _units.genre_of(draft) == "digest" else []
    return [*CHECKS, *figure, *digest, *(["union"] if _assembled(draft) else [])]


def _recorded(draft: Path) -> list[str]:
    try:
        return recorded_queries(dossier.dossier_dir(draft))
    except dossier.DossierError:
        return []


# In nanoseconds: a run writes its Markdown first and its renders in the same second.
def _current(path: Path, report: Path) -> bool:
    if path.suffix not in (".pdf", ".tex"):
        return path.is_file()
    return (
        path.is_file() and report.is_file() and path.stat().st_mtime_ns >= report.stat().st_mtime_ns
    )


def _files(draft: Path, kind: str) -> dict[str, str]:
    paths = {fmt: report_dir(draft) / report_name(draft, kind, fmt) for fmt in _FORMATS}
    return {fmt: draft_relpath(path) for fmt, path in paths.items() if _current(path, paths["md"])}


def _placed(draft: Path, found: list[CheckFinding], stale: bool) -> list[CheckFinding]:
    """A stale report's lines are of other text, so they name no section of the draft as it is."""
    if stale or all(each["section"] or each["line"] is None for each in found):
        return found
    sections = dossier.sections(draft.read_text(encoding="utf-8"), latex=is_latex(draft))
    return [
        {**each, "section": each["section"] or section_anchor(sections, each["line"])}
        for each in found
    ]


class _Read(NamedTuple):
    said: str | None
    findings: list[CheckFinding]
    chosen: str | None = None
    authors: tuple[CheckAuthor, ...] = ()


def _read(draft: Path, aid: str, on_disk: bool, asked: bool, recorded: list[str]) -> _Read:
    source = _read_aid_json(draft, aid)
    if source.reason is not None:
        path = review.report_path(draft, aid, "json")
        reason = source.reason.removeprefix(f"{path}: ")
        return _Read(_words.UNREAD.format(reason=reason), [])
    if source.data is None:
        return _Read(_words.NO_DATA if on_disk else None, [])
    rows = _shape.rows(aid, source.data)
    if rows is None:
        return _Read(_words.OLDER, [])
    data = source.data
    if aid == "reader":
        data, rows = _reader.as_it_stands(draft, data)
    return _Read(
        _words.SENTENCES[aid](data, rows),
        findings(aid, data, rows) if asked else [],
        _options.chosen(aid, data, recorded),
        tuple(authors(rows)) if asked and aid == "authorship" else (),
    )


def _check(
    draft: Path, aid: str, report: ReportFile | None, asked: bool, recorded: list[str]
) -> CheckResult:
    on_disk = report is not None and filed(report)
    read = _read(draft, aid, on_disk, asked, recorded)
    stale = report is not None and (
        report["stale"] or (aid == "figure" and on_disk and figures_changed(draft))
    )
    return CheckResult(
        aid=aid,
        said=read.said,
        modified=report["modified"] if report else None,
        read=report["read"] if report else None,
        stale=stale,
        slow=aid in SLOW,
        needs=NO_SEARCH if aid == "coverage" and not recorded else None,
        chosen=read.chosen,
        files=_files(draft, aid) if on_disk else {},
        # A reader's findings are placed in the draft as it is, however old the read.
        findings=_placed(draft, read.findings, stale and aid != "reader"),
        authors=list(read.authors),
    )


def _others(draft: Path, shown: list[str], reports: list[ReportFile]) -> list[OtherReport]:
    return [
        OtherReport(
            kind=report["kind"],
            modified=report["modified"],
            stale=report["stale"],
            files=_files(draft, report["kind"]),
        )
        for report in reports
        if filed(report) and report["kind"] not in (*shown, "agenda")
    ]


INVOCATION = Invocation("review results", Positional("draft", kind="path"), Option("aid", "--aid"))


@results.command(INVOCATION)
def build_results(draft: Path, *, aid: str | None = None) -> ReviewResultsPayload:
    path = review.reviewable(draft)
    on_disk = report_files(path)
    shown = _shown(path, on_disk)
    if aid is not None and aid not in shown:
        raise UsageRefused(f"{path.name} has no {aid} check; it has {', '.join(shown)}.")
    reports = {report["kind"]: report for report in on_disk}
    recorded = _recorded(path)
    return ReviewResultsPayload(
        draft=draft_relpath(path),
        checks=[_check(path, each, reports.get(each), each == aid, recorded) for each in shown],
        others=_others(path, shown, on_disk),
    )
