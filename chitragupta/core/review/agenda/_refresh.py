"""`agenda --baseline`'s refresh: re-run the eight aids over the draft
before the rebuild, and say which of them actually refreshed.

Refreshing first is the point of `--baseline`: re-running `agenda` alone
reads pre-edit `.json` and silently reports unresolved findings resolved.
`support` is included despite its ~21-60 s model-load floor
(docs/REVIEW.md), or `claim-support` goes stale. Each aid's builder comes
from `review._aids` (#850), loaded at call time.
"""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import events
from chitragupta.core.draft import dossier
from chitragupta.core import review
from chitragupta.core.review import _aids
from chitragupta.core.draft.dossier._retrieval import recorded_queries
from chitragupta.core.review.agenda._sources import AID_NAMES


def _coverage_queries(draft: Path) -> list[str]:
    """The queries `coverage` is re-run with: the draft's `retrieval.md`
    rows via `recorded_queries`, revision boundary rows excluded. Empty
    when there is no dossier or no such row, and the caller then skips
    `coverage`; fabricating a query would invent exactly what this
    pipeline refuses.
    """
    try:
        directory = dossier.dossier_dir(draft)
    except dossier.DossierError:
        return []
    if not directory.is_dir():
        return []
    return recorded_queries(directory)


def _aid_options(aid: str, queries: list[str]) -> dict | None:
    """One aid's refresh options, or `None` for one that must be skipped.

    Everything files at `md` alone, saving ~2.5 s a cycle (Decision 6,
    `plans/f3-agenda-reviser.md`); stale `.tex`/`.pdf` are acceptable as
    reports are regenerable. `provenance` always files, so takes no
    `write`, and `coverage` needs the recorded queries. A skipped aid's
    existing `.json` is read as-is.
    """
    if aid == "provenance":
        return {"formats": ("md",)}
    if aid == "coverage":
        if not queries:
            return None
        return {"queries": queries, "write": True, "formats": ("md",)}
    return {"write": True, "formats": ("md",)}


def _mtime_ns(path: Path) -> int | None:
    try:
        return path.stat().st_mtime_ns
    except FileNotFoundError:
        return None


def _snapshot(path: Path) -> tuple[int | None, bytes | None]:
    """`path`'s mtime and bytes before an aid runs, or `(None, None)`."""
    try:
        return path.stat().st_mtime_ns, path.read_bytes()
    except FileNotFoundError:
        return None, None


def _restore(path: Path, snapshot: tuple[int | None, bytes | None]) -> None:
    """Put back what `_snapshot` saw, if a raising aid changed it (#916).

    A failed run's `.json` would otherwise be read as trusted by the next
    bare `agenda`; the old bytes return with their own mtime so staleness
    checks see their real age, and a file the run created is removed.
    "Changed" is bytes or mtime, since a coarse-timestamp rewrite can keep
    the old mtime.
    """
    mtime, content = snapshot
    if _snapshot(path) == snapshot:
        return
    if content is None:
        path.unlink(missing_ok=True)
        return
    path.write_bytes(content)
    os.utime(path, ns=(mtime, mtime))


def _one_line(exc: Exception) -> str:
    """`exc` as `Type: first line of its message`, or the bare type name.
    One line for the report header; the first, since `NoLedger`'s second
    line is the sync instruction `build_agenda_recheck` refuses with up front.
    """
    lines = str(exc).strip().splitlines()
    return f"{type(exc).__name__}: {lines[0]}" if lines else type(exc).__name__


NOT_RUN = "agenda_aid_not_run"


class AidNotRun(TypedDict):
    kind: Literal["agenda_aid_not_run"]
    aid: str
    text: str


def _quiet(outer: events.OnEvent) -> events.OnEvent:
    """`outer`, minus what an aid's command prints on stdout: its report
    and report notices, which would otherwise corrupt `--json` output."""

    def forward(event: events.Event) -> None:
        if event.get("kind") == review.REPORT_READY or event.get("channel") == "report":
            return
        outer(event)

    return forward


def _refresh_one(aid: str, build: Callable, draft: Path, options: dict, errors: dict) -> bool:
    path = review.report_path(draft, aid, "json")
    # Read for every aid: once it has raised, the old bytes are gone.
    snapshot = _snapshot(path)
    try:
        build(draft, **options)
    except _aids.NOT_RUN.get(aid, ()) as exc:
        events.emit(AidNotRun(kind=NOT_RUN, aid=aid, text=str(exc)))
        return False
    except Exception as exc:  # noqa: BLE001 -- see refresh_aids: one aid must not sink the recheck
        errors[aid] = _one_line(exc)
        _restore(path, snapshot)
        text = f"[warn] {aid} raised during refresh: {errors[aid]}"
        events.emit(events.Notice(kind="notice", channel="note", text=text))
        return False
    return _mtime_ns(path) not in (None, snapshot[0])


def refresh_aids(draft: Path) -> tuple[dict[str, bool | None], dict[str, str]]:
    """Re-run the eight aids over `draft` and return
    `({aid: refreshed}, {aid: error})`, the second only for aids that raised.

    `True` means the builder returned and the `.json` was (re)written by
    this call; `False` is any other outcome, including a refusal its
    command exits on (`_aids.NOT_RUN`: `support` without the enrich stack),
    since the old `.json` would otherwise be served as this edit's findings
    (#837). `None` is `coverage` with no recorded query. "Written" is an
    `st_mtime_ns` change: a coarse filesystem can read a real refresh as
    not refreshed, the safe direction.

    Only `Exception` is caught (#893): what the aid wrote is undone
    (`_restore`) and its reason goes to the map and a `[warn]` note.
    `KeyboardInterrupt` stays loud.
    """
    queries = _coverage_queries(draft)
    refreshed: dict[str, bool | None] = {}
    errors: dict[str, str] = {}
    with events.sink(_quiet(events.current())):
        for aid in AID_NAMES:
            options = _aid_options(aid, queries)
            if options is None:
                refreshed[aid] = None
                continue
            refreshed[aid] = _refresh_one(aid, _aids.builder(aid), draft, options, errors)
    return refreshed, errors
