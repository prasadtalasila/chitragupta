"""`dossier points`' parser and text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_headings import mismatch_lines
from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP
from chitragupta.core.draft.dossier._points_markers import LABELS, Kind
from chitragupta.core.draft.dossier._points_command import (
    DossierPointsPayload,
    PointEntry,
    PointPair,
    PointsReport,
    UnsupportedEntry,
    build_dossier_points,
)
from chitragupta.core.draft.dossier._points_compare import NOTES
from chitragupta.core.refusals import Refusal

_LABEL_OF = {kind: label for label, kind in LABELS.items()}
_FAULTS = {
    "no_source": "cites nothing and is not marked (uncited)",
    "uncited_in_survey": "is marked (uncited), which a survey may not use",
}


def add_points_parser(sub) -> None:
    p_points = sub.add_parser(
        "points",
        help="A skeleton draft's points, and what the author kept, moved, cut and added",
    )
    p_points.add_argument("draft", help=DRAFT_PATH_HELP)
    p_points.add_argument(
        "--settle",
        nargs=2,
        action="append",
        metavar=("ID", "same|cut"),
        help="Record the author's answer about one possible rewording: the same point, or the "
        "old one was cut (repeatable)",
    )
    p_points.add_argument("--json", action="store_true", help=JSON_HELP)


def _said(entry: PointEntry) -> str:
    return f"{entry['section'] or '(no heading)'}: {_LABEL_OF[entry['kind']]}: {entry['text']}"


def listed_count(report: PointsReport) -> int:
    """`Serves:` lines are listed nowhere, so they are not counted."""
    return sum(entry["kind"] != "serves" for entry in report["entries"])


def _noted(title: str, kind: Kind, report: PointsReport) -> Iterator[Line]:
    found = [entry for entry in report["entries"] if entry["kind"] == kind]
    if found:
        yield out(f"\n{title}: {len(found)}\n")
    for entry in found:
        yield out(
            f"  line {entry['line']}  {entry['section'] or '(no heading)'}: {entry['text']}\n"
        )


def _entries(title: str, entries: list[PointEntry]) -> Iterator[Line]:
    if entries:
        yield out(f"\n{title}: {len(entries)}\n")
    for entry in entries:
        yield out(f"  line {entry['line']}  {_said(entry)}\n")


def _moved(pairs: list[PointPair]) -> Iterator[Line]:
    if pairs:
        yield out(f"\nMoved: {len(pairs)}\n")
    for pair in pairs:
        came = pair["was"]["section"]
        if came == pair["now"]["section"]:
            origin = ""
        else:
            origin = f" (was under {came or 'no heading'})"
        yield out(f"  line {pair['now']['line']}  {_said(pair['now'])}{origin}\n")


def _support(pairs: list[PointPair]) -> Iterator[Line]:
    if pairs:
        yield out(f"\nSupport changed: {len(pairs)}\n")
    for pair in pairs:
        yield out(f"  line {pair['now']['line']}  {_said(pair['now'])}\n")
        yield out(f"      was  {pair['was']['support'] or '(none)'}\n")
        yield out(f"      now  {pair['now']['support'] or '(none)'}\n")


def _uncertain(report: PointsReport) -> Iterator[Line]:
    if not report["uncertain"]:
        return
    yield out(f"\nReworded, or cut? {len(report['uncertain'])}\n")
    for pair in report["uncertain"]:
        yield out(f"  {pair['id']}  was  {_said(pair['was'])}\n")
        yield out(f"            now  {_said(pair['now'])}\n")
    yield out("  Settle each with --settle <id> same, or --settle <id> cut.\n")


def _unsupported(found: list[UnsupportedEntry]) -> Iterator[Line]:
    if found:
        yield out(f"\nWithout support: {len(found)}\n")
    for one in found:
        fault = _FAULTS.get(one["fault"], f"no evidence.md block for {', '.join(one['missing'])}")
        yield out(f"  line {one['entry']['line']}  {_said(one['entry'])} -- {fault}\n")


def changes_lines(report: PointsReport) -> Iterator[Line]:
    """All but the points themselves; `dossier stage` prints it too."""
    yield from _uncertain(report)
    if report["unparsed"]:
        yield out(f"\nNeither a point nor a one-line entry: {len(report['unparsed'])}\n")
    for one in report["unparsed"]:
        yield out(f"  line {one['line']}  {one['text']}\n")
    yield from _entries("Cut", report["cut"])
    yield from _moved(report["moved"])
    yield from _entries("New", report["new"])
    yield from _support(report["support_changed"])
    yield from _unsupported(report["unsupported"])
    yield from _noted("Claims without a source", "not_grounded", report)
    yield from _noted("Picks not used", "unused_pick", report)
    if report["objectives_unserved"]:
        yield out(f"\nObjectives nothing serves: {len(report['objectives_unserved'])}\n")
    for objective in report["objectives_unserved"]:
        yield out(f"  Objective {objective['number']}: {objective['text']}\n")
    yield from mismatch_lines(report["draft"], report["heading_mismatches"])
    if report["prunable"]:
        yield out("\nNo longer cited, so `dossier prune` can remove their evidence.md blocks:\n")
        yield out(f"  {', '.join(report['prunable'])}\n")


def points_lines(payload: DossierPointsPayload) -> Iterator[Line]:
    count = listed_count(payload)
    where = f", as kept in {payload['read_from']}" if payload["read_from"] else ""
    yield out(f"{payload['draft']}{where}: {count} entr{'y' if count == 1 else 'ies'}\n")
    if payload["baseline"] is None:
        yield out("No skeleton snapshot yet, so there is nothing to compare with.\n")
        yield from _entries(
            "Entries", [one for one in payload["entries"] if one["kind"] not in NOTES]
        )
    else:
        yield out(f"Compared with {payload['baseline']}.\n")
        yield from _entries("Kept", [pair["now"] for pair in payload["kept"]])
    yield from changes_lines(payload)


COMMANDS = {
    "points": Command(
        build_dossier_points,
        lambda a: build_dossier_points(a.draft, sum(a.settle or [], [])),
        points_lines,
        {Refusal: ERROR},
    ),
}
