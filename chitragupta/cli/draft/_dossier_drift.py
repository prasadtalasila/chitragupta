"""`dossier status --all`'s text: every dossier's drift, then how to read it."""

from collections.abc import Callable, Iterator
from typing import Any

from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier._drift import is_clean
from chitragupta.core.draft.dossier._status import DossierStatusPayload

# Findings of one kind shown before summarising; the remainder is always
# counted out loud, never truncated silently.
_SHOWN = 10


def drift_lines(payload: DossierStatusPayload) -> Iterator[Line]:
    reports = payload["dossiers"]
    if not reports:
        yield out(f"No dossiers under {payload['dossiers_dir']}.\n")
        return
    yield out(f"Corpus drift across {len(reports)} dossier(s):\n\n")
    for report in reports:
        yield from _drift(report)
    yield from _coda(reports, payload["ledger"])


def _drift(report: dict[str, Any]) -> Iterator[Line]:
    name = f"  {report['name']}{'' if report['draft'] else '   (draft missing)'}"
    if not report["corpus_available"]:
        yield out(f"{name}\n    drift unavailable -- no readable ledger.\n")
        return
    if is_clean(report):
        moved = " (corpus moved, nothing this dossier relies on)" if report["drifted"] else ""
        yield out(f"{name}\n    no drift{moved}.\n")
        return
    yield out(f"{name}\n")
    yield from _findings(report)


def _findings(report: dict[str, Any]) -> Iterator[Line]:
    if report["missing"]:
        yield from _capped(
            f"    {len(report['missing'])} cited citekey(s) no longer in the ledger:",
            list(report["missing"].items()),
            _missing,
        )
    if report["renamed"]:
        yield from _capped(
            f"    {len(report['renamed'])} citekey(s) renamed; swap them with "
            "`chitragupta draft dossier apply-renames "
            f"{report['draft'] or '<draft>'}`:",
            list(report["renamed"].items()),
            _renamed,
        )
    if report["unresolved_collections"]:
        yield from _capped(
            f"    {len(report['unresolved_collections'])} recorded collection(s) no longer "
            "resolve; ask which slug path the draft is scoped to (`corpus ledger "
            "--collections`):",
            report["unresolved_collections"],
            lambda value: [f"      {value}"],
        )
    if report["candidates"]:
        yield from _capped(
            f"    {len(report['candidates'])} new candidate(s) matching this "
            "dossier's recorded queries:",
            report["candidates"],
            _candidate,
        )
    # Only alongside a real finding: on its own it is true forever and
    # would bury the drift.
    if report["reconsider"]:
        yield from _capped(
            f"    {len(report['reconsider'])} previously rejected paper(s) "
            "these queries still reach:",
            report["reconsider"],
            _reconsider,
        )


def _capped(header: str, items: list, render: Callable[[Any], list[str]]) -> Iterator[Line]:
    yield out(f"{header}\n")
    for item in items[:_SHOWN]:
        yield from (out(f"{line}\n") for line in render(item))
    if len(items) > _SHOWN:
        yield out(f"      ... and {len(items) - _SHOWN} more\n")


def _missing(item) -> list[str]:
    citekey, in_sections = item
    where = f"  cited in: {', '.join(in_sections)}" if in_sections else ""
    return [f"      {citekey}{where}"]


def _renamed(item) -> list[str]:
    old, rename = item
    pdf = "same PDF" if rename["same_pdf"] else "different PDF"
    where = f"  cited in: {', '.join(rename['sections'])}" if rename["sections"] else ""
    return [f"      {old} -> {rename['new']} ({pdf}){where}"]


def _candidate(candidate) -> list[str]:
    title = f"  {candidate['title']}" if candidate["title"] else ""
    return [
        f"      {candidate['citekey']}{title}",
        f"        surfaced by: {'; '.join(candidate['queries'])}",
    ]


def _reconsider(entry) -> list[str]:
    title = f"  {entry['title']}" if entry["title"] else ""
    return [f"      {entry['citekey']}{title}", f"        rejected because: {entry['reason']}"]


def _coda(reports: list[dict[str, Any]], ledger: str) -> Iterator[Line]:
    stale = [r for r in reports if not is_clean(r)]
    # No readable ledger is not "nothing to find": reporting it current
    # would assert a check that never ran.
    unknown = [r for r in reports if not r["corpus_available"]]
    yield out("\n")
    if unknown:
        yield out(
            f"  {len(unknown)} of {len(reports)} dossier(s) could not be checked: "
            f"no readable ledger at {ledger}.\n"
            "  Run `python -m chitragupta.corpus sync` to build one; until then drift is unknown,\n"
            "  not absent.\n"
        )
    if not stale:
        if not unknown:
            yield out("  Every dossier is current against the corpus.\n")
        return
    yield out(
        f"  {len(stale)} of {len(reports)} dossier(s) have drifted.\n"
        "  A missing citekey is a defect: the draft cites what the corpus no\n"
        "  longer has. A candidate is a decision, not a defect -- re-search only\n"
        "  if the change you are making touches a sub-theme it could bear on.\n"
    )
    if any(r["reconsider"] for r in stale):
        yield out(
            "  Candidates exclude everything in `rejected.md`; the reconsider list is\n"
            "  the exception, shown with its reason so you can judge whether it holds.\n"
        )
    else:
        yield out(
            "  `rejected.md` was already subtracted, so nothing here was turned down before.\n"
        )
