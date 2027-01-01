"""`agenda --baseline`'s refresh: re-run the aids over the draft before the rebuild, and say which
of them actually refreshed. `support` is included despite its model-load cost, or `claim-support`
goes stale.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import events, report_staging
from chitragupta.core.draft import dossier
from chitragupta.core import review
from chitragupta.core.review import _aids
from chitragupta.core.draft.dossier._retrieval import recorded_queries
from chitragupta.core.review.agenda._sources import AID_NAMES


def _coverage_queries(draft: Path) -> list[str]:
    """The draft's `retrieval.md` rows, revision boundary rows excluded. Empty when there is none,
    and the caller then skips `coverage` rather than fabricate a query.
    """
    try:
        directory = dossier.dossier_dir(draft)
    except dossier.DossierError:
        return []
    if not directory.is_dir():
        return []
    return recorded_queries(directory)


def _aid_options(aid: str, queries: list[str]) -> dict | None:
    """`None` for an aid that must be skipped: `reader` needs an agent. Everything files at `md`
    alone; stale `.tex`/`.pdf` are acceptable as reports are regenerable. `provenance` always files,
    so takes no `write`.
    """
    if aid == "reader":
        return None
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


def _one_line(exc: Exception) -> str:
    """First line only: `NoLedger`'s second line is the sync instruction `build_agenda_recheck`
    refuses with up front.
    """
    lines = str(exc).strip().splitlines()
    return f"{type(exc).__name__}: {lines[0]}" if lines else type(exc).__name__


NOT_RUN = "agenda_aid_not_run"


class AidNotRun(TypedDict):
    kind: Literal["agenda_aid_not_run"]
    aid: str
    text: str


def _quiet(outer: events.OnEvent) -> events.OnEvent:
    """Minus an aid's report and report notices, which would corrupt `--json` output."""

    def forward(event: events.Event) -> None:
        if event.get("kind") == review.REPORT_READY or event.get("channel") == "report":
            return
        outer(event)

    return forward


def _refresh_one(aid: str, build: Callable, draft: Path, options: dict, errors: dict) -> bool:
    path = review.report_path(draft, aid, "json")
    before = _mtime_ns(path)
    try:
        # Its own filing: what it wrote before raising is discarded, or the next bare `agenda`
        # would read it as trusted (#916).
        with report_staging.filing(draft, named=False):
            build(draft, **options)
    except _aids.NOT_RUN.get(aid, ()) as exc:
        events.emit(AidNotRun(kind=NOT_RUN, aid=aid, text=str(exc)))
        return False
    except Exception as exc:  # noqa: BLE001 -- see refresh_aids: one aid must not sink the recheck
        errors[aid] = _one_line(exc)
        text = f"[warn] {aid} raised during refresh: {errors[aid]}"
        events.emit(events.Notice(kind="notice", channel="note", text=text))
        return False
    return _mtime_ns(path) not in (None, before)


def refresh_aids(draft: Path) -> tuple[dict[str, bool | None], dict[str, str]]:
    """Returns `({aid: refreshed}, {aid: error})`. `True` means this call (re)wrote the `.json`;
    `False` is any other outcome, including a refusal, since the old `.json` would otherwise be
    served as this edit's findings (#837); `None` is an aid not run: `reader`, or
    `coverage` with no recorded query. "Written" is an `st_mtime_ns` change: a coarse filesystem can
    read a real refresh as not refreshed, the safe direction.

    Only `Exception` is caught (#893): `KeyboardInterrupt` stays loud.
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
