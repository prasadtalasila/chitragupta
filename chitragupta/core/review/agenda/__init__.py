"""One ranked, deduplicated worklist merged across the other review aids, `style/check.py`'s prose
findings, the dossier's drift report, and its recorded-but-uncited citekeys. Deterministic,
stdlib-only, no lock, exits 0 whatever it finds.

The bare mode reads the aids' `.json` files and never runs an aid; no dossier still yields an
agenda, with the absence named. Neither it nor `--accept` touches the draft. `--baseline` re-runs
the aids first: a pre-edit `.json` would silently report an unresolved finding resolved.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from chitragupta.core import events, results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.policy import guard
from chitragupta.core.progname import shell_line
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review.agenda._payload import (
    AcceptedRecord,
    AgendaItem,
    AgendaSources,
    BaselineItem,
    StaleSpan,
)
from chitragupta.core.review.agenda import (
    _accept,
    _dedup,
    _items,
    _order,
    _recheck,
    _refresh,
    _render,
    _sources,
    _stale,
)

# A backstop against a miscounting bug in the agenda-reviser loop, not a cost control.
PASS_BOUND = 3


@dataclass
class Agenda:
    draft: Path
    sources: _sources.Sources
    items: list = field(default_factory=list)
    # Stale items, reported and never repaired (`_stale.py`); off `items`, since a reviser could
    # act on one there.
    stale: list = field(default_factory=list)
    # Accepted items, kept so the report lists them beside what they silence and `--accept` of an
    # accepted id says so.
    suppressed: list = field(default_factory=list)

    @property
    def objective_class_count(self) -> int:
        """Unattended items only: the agenda-reviser loop terminates on this count. An aid
        `--baseline` failed to refresh contributes nothing (#837).
        """
        skipped = _sources.unverified_classes(self.sources.not_refreshed())
        return sum(1 for item in self.items if item.unattended and item.cls not in skipped)


def collect_agenda(
    draft: Path,
    refreshed: "dict[str, bool | None] | None" = None,
    errors: "dict[str, str] | None" = None,
) -> Agenda:
    """Both filters run last, once over the ordered list: `_dedup.merge` sees every item, and
    nothing is re-ordered.
    """
    # Refusal before acceptance: `verbatim-run` is both stale-refusable and acceptable, and a
    # refused finding's record would otherwise read `suppressed: true`, claiming a judgement
    # honoured for an item never raised.
    sources = _sources.collect(draft, refreshed, errors)
    text = draft.read_text(encoding="utf-8")
    sections = dossier.sections(text, latex=is_latex(draft))
    items = _items.all_items(sources, sections)
    items, stale = _stale.partition(text, _order.sort(_dedup.merge(items)))
    items, suppressed = _accept.partition(items, sources.accepted)
    return Agenda(draft, sources, items=items, stale=stale, suppressed=suppressed)


class AgendaReport(review.AidEnvelope):
    view: Literal["report"]
    sources: AgendaSources
    pass_bound: int
    objective_class_count: int
    items: list[AgendaItem]
    stale_spans: list[StaleSpan]
    accepted: list[AcceptedRecord]


class AgendaPayload(AgendaReport, results.Noted):
    written: dict[str, str]
    accepted_now: list[str]
    unaccepted_now: list[str]


class AgendaRecheckReport(review.AidEnvelope):
    view: Literal["recheck"]
    baseline: str
    objective_before: int
    objective_after: int
    objective_delta: int
    objective_new: int
    resolved: list[BaselineItem]
    persisting: list[AgendaItem]
    new: list[AgendaItem]
    accepted: list[BaselineItem]
    not_refreshed: list[str]
    refresh_errors: dict[str, str]


class AgendaRecheckPayload(AgendaRecheckReport, results.Noted):
    written: dict[str, str]


def _said(messages: list[str]) -> list[str]:
    for message in messages:
        events.emit(events.Notice(kind="notice", channel="report", text=message))
    return messages


def _accept_ids(draft: Path, ids: Sequence[str]) -> list[str]:
    """Applied before any refresh: the ids were read off the pre-refresh report, and filing after
    makes the report agree with it.
    """
    if not ids:
        return []
    with _accept.locked(draft):
        return _said(_accept.apply(draft, collect_agenda(draft), ids))


def _unaccept_ids(draft: Path, ids: Sequence[str]) -> list[str]:
    if not ids:
        return []
    with _accept.locked(draft):
        return _said(_accept.unaccept(draft, ids))


def _file(
    draft: Path,
    formats: Sequence[str],
    env: Envelope,
    notes: list[str],
    refreshed=None,
    errors=None,
    *,
    clicked: bool = False,
) -> tuple[AgendaReport, dict[str, str]]:
    """Filed in both modes: it is what the next run reads as a baseline, so it records the bare
    command even under `--baseline`.
    """
    agenda = collect_agenda(draft, refreshed, errors)
    if agenda.sources.reader_unshown:
        events.note(agenda.sources.reader_unshown)
    command = env["command"]
    report = review.placed(env, _render.agenda_payload(agenda, command))
    if not guard.files():
        return report, {}
    if clicked:
        formats = _drop_renders(draft)
    body = _render.render_markdown(agenda, command)
    return report, review.file_report(draft, "agenda", report, body, formats, notes)


def _drop_renders(draft: Path) -> list[str]:
    """An accept or un-accept files only the `.md` and `.json`: a LuaLaTeX render would make each
    click wait seconds. Earlier renders would read as current, so they go.
    """
    gone = [fmt for fmt in review.FORMATS[1:] if review.report_path(draft, "agenda", fmt).exists()]
    for fmt in gone:
        review.report_path(draft, "agenda", fmt).unlink(missing_ok=True)
    if gone:
        events.note(
            f"removed this agenda's earlier {' and '.join(gone)}: an accept or un-accept files "
            f"only its .md and .json, so they would no longer match it; {_rerun(draft)} to "
            "render them again"
        )
    return ["md"]


def _rerun(draft: Path) -> str:
    relpath = dossier.draft_relpath(draft)
    again = shell_line(["chitragupta", "review", "agenda", relpath])
    if again is None:
        return f"run the bare review agenda again for the draft {relpath}"
    return f"run `{again}`"


# `--accept` is a one-time write, recorded in the acceptance file's own envelope; `--baseline`
# names the comparison, never the filed report.
INVOCATION = Invocation(
    "review agenda",
    Positional("draft", kind="path"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
    Option("accept", "--accept", kind="append", recorded=False),
    Option("unaccept", "--unaccept", kind="append", recorded=False),
    Option("baseline", "--baseline", kind="path"),
    slow=True,
)


# Filed whatever the output mode, since the next baseline needs it; no write lock, and no aid is
# run.
@results.command(INVOCATION)
def build_agenda(
    draft: Path,
    *,
    accept: Sequence[str] = (),
    unaccept: Sequence[str] = (),
    formats: Sequence[str] = review.FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> AgendaPayload:
    draft_path = review.reviewable(draft)
    _accept.check_unaccept(draft_path, unaccept, accept)
    accepted_now = _accept_ids(draft_path, accept)
    unaccepted_now = _unaccept_ids(draft_path, unaccept)
    clicked = bool(accept or unaccept)
    report, written = _file(draft_path, formats, envelope, notes, clicked=clicked)
    review.show(report)
    return AgendaPayload(
        **report, written=written, accepted_now=accepted_now, unaccepted_now=unaccepted_now
    )


# The order is load-bearing: the baseline loads first, since a bad one is a usage error and is
# usually the very file this run overwrites; then the ledger (#893), before any acceptance, refresh
# or filing.
@results.command(INVOCATION)
def build_agenda_recheck(
    draft: Path,
    baseline: str | Path,
    *,
    accept: Sequence[str] = (),
    unaccept: Sequence[str] = (),
    formats: Sequence[str] = review.FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> AgendaRecheckPayload:
    draft_path = review.reviewable(draft)
    try:
        basis = _recheck.load_baseline(baseline)
        review.require_baseline_for(draft_path, basis, baseline)
    except ValueError as exc:
        raise UsageRefused(str(exc)) from exc
    ledger.read_connection().close()
    _accept.check_unaccept(draft_path, unaccept, accept)
    _accept_ids(draft_path, accept)
    _unaccept_ids(draft_path, unaccept)
    refreshed, errors = _refresh.refresh_aids(draft_path)
    regenerating = INVOCATION.command({"draft": draft, "formats": formats})
    filed: Envelope = {**envelope, "command": regenerating}
    report, written = _file(draft_path, formats, filed, notes, refreshed, errors)
    compared = _recheck.recheck(draft_path, baseline, report, basis, envelope["command"])
    recheck = review.placed(envelope, compared)
    review.show(recheck)
    return AgendaRecheckPayload(**recheck, written=written)
