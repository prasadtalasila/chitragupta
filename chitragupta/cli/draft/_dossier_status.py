"""`dossier status`'s text: what one dossier holds, or `--all`'s drift."""

from collections.abc import Iterator
from typing import Any

from chitragupta.core.progname import prog_for
from chitragupta.cli.draft._dossier_drift import drift_lines
from chitragupta.cli.draft._dossier_headings import mismatch_lines
from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.cli.draft._dossier_steps import steps_lines
from chitragupta.core.draft.dossier import EVIDENCE_MD, REJECTED_MD, DossierError
from chitragupta.core.draft.dossier._draft_fingerprint import Staleness, status_lines
from chitragupta.core.draft.dossier._stage import next_step
from chitragupta.core.draft.dossier._status import DossierStatusPayload, build_dossier_status
from chitragupta.core.draft.dossier._status_entries import StatusEntry
from chitragupta.core.draft.dossier._versions_summary import VersionsSummary
from chitragupta.core.refusals import UsageRefused


def dossier_status_lines(payload: DossierStatusPayload) -> Iterator[Line]:
    if payload["view"] == "drift":
        yield from drift_lines(payload)
        return
    if payload["view"] == "steps":
        yield from steps_lines(payload["dossiers"][0])
        return
    (report,) = payload["dossiers"]
    if payload["view"] == "no_dossier":
        yield out(f"No dossier at {report['dossier']}.\n")
        yield out(
            f"Create one with `{prog_for('draft')} dossier init "
            f"{payload['requested']} --genre <genre>`.\n"
        )
        return
    yield out(f"Dossier: {report['dossier']}\n")
    for carry in report["unfinished_carries"]:
        yield out(
            f"Unfinished carry, Undo or rollback {carry}: the next carry, Undo or rollback on "
            "this draft, "
            "or the next webapp start, finishes it.\n"
        )
    yield from _stage(report)
    yield from _files(report)
    if report["versions"] is not None:
        yield out(f"{_versions(report['versions'])}\n")
    yield from _retrieval(report)
    yield from _outline(report)
    yield from _picks(report)
    yield from mismatch_lines(report["draft"] or "", report["heading_mismatches"])
    yield out("\n")
    yield from _drift(report, payload["ledger"])
    yield from _fingerprint(report["fingerprint"])


def _stage(report: StatusEntry) -> Iterator[Line]:
    if report["stage"]:
        step = next_step(report["draft"] or "<draft>", report["stage"])
        yield out(f"Stage: {report['stage']}{f' -- {step}' if step else ''}\n")


def _files(report: StatusEntry) -> Iterator[Line]:
    if report["draft"] is not None:
        yield out(f"  draft         {report['draft']} ({report['sections']} sections)\n")
    else:
        yield out("  draft         MISSING -- the dossier outlived its draft\n")
    for entry in report["files"]:
        name, entries = entry["name"], entry["entries"]
        if not entry["present"]:
            yield out(f"  {name:<14}absent\n")
        elif not entries:
            yield out(f"  {name:<14}empty (skeleton only)\n")
        elif entry["shape"] == "prose":
            yield out(f"  {name:<14}filled in\n")
        else:
            yield out(f"  {name:<14}{entries} entr{'y' if entries == 1 else 'ies'}\n")


def _versions(summary: VersionsSummary) -> str:
    if summary["unreadable"] is not None:
        return f"Versions: unreadable -- {summary['unreadable']}"
    if not summary["count"]:
        return "Versions: none yet"
    return f"Versions: {summary['count']}, latest {summary['latest']} ({summary['taken_on']})"


def _entries(report: StatusEntry, name: str) -> int:
    return next((f["entries"] for f in report["files"] if f["name"] == name), 0)


def _retrieval(report: StatusEntry) -> Iterator[Line]:
    if not report["retrieval_calls"]:
        return
    kept, rejected = _entries(report, EVIDENCE_MD), _entries(report, REJECTED_MD)
    yield out(
        f"\nRetrieval: {report['retrieval_calls']} call(s) returned "
        f"{report['retrieval_chars']:,} characters\n"
    )
    if kept or rejected:
        yield out(f"  {kept} kept, {rejected} rejected\n")
    else:
        # Searched but recorded nothing. "no entries", not "empty", which means skeleton-only
        # above.
        yield out("  but evidence.md and rejected.md hold no entries -- this run\n")
        yield out("  searched and recorded nothing it found, so a revision will\n")
        yield out("  have to re-retrieve and re-judge the same candidates.\n")
    if len(report["revisions"]) > 1:
        yield out("  by revision:\n")
        for segment in report["revisions"]:
            yield out(
                f"    {segment['label']:<24}{segment['calls']} call(s), "
                f"{segment['chars']:,} characters\n"
            )


def _outline(report: StatusEntry) -> Iterator[Line]:
    drift = report["outline"]
    if drift is None:
        return
    run, empty = drift["run"], drift["empty"]
    no_evidence = f" ({len(empty)} with no evidence)" if empty else ""
    yield out(
        f"\nOutline: {len(run)} declared quer{'y' if len(run) == 1 else 'ies'} "
        f"run{no_evidence}, {len(drift['not_run'])} not, {len(drift['extended'])} extended, "
        f"{len(drift['regrounded'])} regrounded.\n"
    )
    for entry in empty:
        yield out(f"  no evidence  {entry['heading']}: {entry['query']!r}\n")
    for entry in drift["not_run"]:
        yield out(f"  not run   {entry['heading']}: {entry['query']!r}\n")
    for query in drift["extended"]:
        yield out(f"  extended  {query!r}\n")
    for query in drift["regrounded"]:
        yield out(f"  regrounded  {query!r}\n")


def _picks(report: StatusEntry) -> Iterator[Line]:
    picks = report["picks"]
    if not picks:
        return
    orphaned, absent = picks["orphaned"], picks["absent"]
    lost = f"; {len(orphaned)} under a heading the draft no longer has" if orphaned else ""
    yield out(f"\nPicks: {picks['total']} in {picks['sections']} sections{lost}\n")
    for pick in orphaned:
        page = "?" if pick["page"] is None else pick["page"]
        yield out(f"  no heading  {pick['heading']}: {pick['citekey']}, p. {page}\n")
    for citekey in absent:
        yield out(f"  not in the ledger  {citekey}\n")


def _drift(report: StatusEntry, ledger: str) -> Iterator[Line]:
    recorded, current = report["recorded"], report["current"]
    if current is None:
        yield out(f"Corpus drift: unavailable -- no readable ledger at {ledger}.\n")
        return
    if recorded is None:
        yield out("Corpus drift: unavailable -- scope.md records no corpus fingerprint.\n")
        yield out(f"  now: {current[0]} citekeys, digest {current[1]}\n")
        return
    yield out("Corpus drift since this draft:\n")
    yield out(f"  recorded  {recorded[0]} citekeys, digest {recorded[1]}\n")
    yield out(f"  now       {current[0]} citekeys, digest {current[1]}\n")
    if not report["drifted"]:
        yield out("  unchanged -- the dossier's evidence is current.\n")
        return
    yield out(f"  CHANGED ({current[0] - recorded[0]:+d} citekeys)\n")
    yield from _unconsidered(report["unconsidered"])


def _unconsidered(unconsidered: list[str]) -> Iterator[Line]:
    if not unconsidered:
        return
    shown = unconsidered[:10]
    yield out(f"\n  {len(unconsidered)} citekey(s) in the ledger appear nowhere in this dossier:\n")
    for citekey in shown:
        yield out(f"    {citekey}\n")
    if len(unconsidered) > len(shown):
        yield out(f"    ... and {len(unconsidered) - len(shown)} more\n")
    yield out("\n  Re-search only if the change you are making touches a sub-theme\n")
    yield out("  these could bear on. Drift is not itself a reason to redraft.\n")


def _fingerprint(report: dict[str, Any] | None) -> Iterator[Line]:
    if report is None:
        return
    yield out("\n")
    for line in status_lines(Staleness(**report)):
        yield out(f"{line}\n")


COMMANDS = {
    "status": Command(
        build_dossier_status,
        lambda a: build_dossier_status(a.draft, all_dossiers=a.all, steps=a.steps, as_json=a.json),
        dossier_status_lines,
        {UsageRefused: ERROR, DossierError: ERROR},
    ),
}
