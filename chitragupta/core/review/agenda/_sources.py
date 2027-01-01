"""Reads the inputs `agenda` merges, each degrading to "absent" rather than raising. The aids'
`.json` files are read, never recomputed; inputs with no artefact are computed in-process.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import check as style_check
from chitragupta.core import review
from chitragupta.core.draft.dossier._draft_fingerprint import recorded_but_uncited
from chitragupta.core.draft.dossier._drift import Drift
from chitragupta.core.review._filed_reports import older_than_draft
from chitragupta.core.review import _reader_filed
from chitragupta.core.review._reader_report import ReaderFinding
from chitragupta.core.review.agenda import _accept

# Derived from `review.AIDS`, so a new aid is included unless named here. `union` is excluded: its
# findings are about an assembled book. `digest` is excluded: its classes mean nothing outside a
# digest, and `--baseline` would run it over prose that is not one. `authorship` is excluded: it is
# read by a person only.
_CONTINUOUS = ("authorship",)
AID_NAMES = tuple(
    aid for aid in review.AIDS if aid not in ("agenda", "union", "digest") + _CONTINUOUS
)

# Item classes raised from an aid's `.json`, and which aid. The others are computed in-process each
# run, so no failed refresh leaves them stale.
CLASS_AIDS = {
    "verbatim-run": "verbatim",
    "unsupported-claim": "provenance",
    "claim-support": "support",
    "uncited-claim": "uncited",
    "misquoted": "quotation",
    "reader-correction": "reader",
    "reader-wording": "reader",
}


def unverified_classes(aids) -> set[str]:
    """What a not-refreshed aid leaves unverified (#837)."""
    return {cls for cls, aid in CLASS_AIDS.items() if aid in aids}


@dataclass
class AidSource:
    """`stale` (older than the draft, or for `reader` any part of it) is a header caveat, never a
    merge signal. `refreshed` is `None` if not attempted, `False` if failed, which keeps that aid's
    items out of `Agenda.objective_class_count` (#837). `refresh_error` is why a refresh raised,
    distinct from `reason` ("could not be read"); both can hold at once.
    """

    available: bool = False
    stale: bool = False
    data: dict | None = None
    reason: str | None = None
    refreshed: bool | None = None
    refresh_error: str | None = None

    def flags(self) -> dict:
        return {
            "available": self.available,
            "stale": self.stale,
            "refreshed": self.refreshed,
            "refresh_error": self.refresh_error,
        }


@dataclass
class StyleSource:
    """`partial` means Vale did not run, so `prose` is under-reported; the header must say so, or
    `Agenda.objective_class_count` is silently short.
    """

    available: bool = False
    partial: bool = False
    data: dict | None = None
    reason: str | None = None

    @property
    def silenced(self) -> int:
        return (self.data or {}).get("silenced", 0)


@dataclass
class DriftSource:
    """`available=False` (not under content/drafts/, or no dossier) is a reduced source set, not a
    refusal; `corpus_available` is the separate dossier-but-no-ledger case.
    """

    available: bool = False
    corpus_available: bool = False
    data: Drift | None = None


@dataclass
class RecordedSource:
    """Separate from `DriftSource` because it needs no ledger."""

    available: bool = False
    data: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class Sources:
    aids: dict[str, AidSource]
    style: StyleSource
    drift: DriftSource
    recorded: RecordedSource
    # Defaulted so a hand-built `Sources` keeps working.
    accepted: _accept.AcceptedSource = field(default_factory=_accept.AcceptedSource)
    # The filed read-through's findings that still stand, the dismissed ones included.
    reader: list[ReaderFinding] = field(default_factory=list)
    # What is said of those not shown: a paper they name is not in the ledger.
    reader_unshown: str = ""

    def not_refreshed(self) -> list[str]:
        return [aid for aid, source in self.aids.items() if source.refreshed is False]


def _read_aid_json(draft: Path, aid: str) -> AidSource:
    path = review.report_path(draft, aid, "json")
    if not path.is_file():
        return AidSource()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        # A truncated, hand-edited or undecodable sidecar degrades to absent with its reason, rather
        # than taking the agenda down.
        return AidSource(reason=f"{path}: {exc}")
    problem = _shape_problem(draft, data)
    if problem is not None:
        return AidSource(reason=f"{path}: {problem}")
    age = _reader_filed.age(draft, data) if aid == "reader" else None
    stale = age.stale if age else older_than_draft(draft, data, path)
    return AidSource(available=True, stale=stale, data=data)


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


# The finding fields the item builders read, and what each must be when present. A field absent
# from a finding is the builders' own business; a wrong type would raise inside them.
_FIELDS = (
    ("text", lambda v: isinstance(v, str), ("id", "citekey", "claim", "quote", "sentence")),
    (
        "text or null",
        lambda v: v is None or isinstance(v, str),
        ("draft_text", "source_text", "fragment", "tier", "band", "severity", "verdict"),
    ),
    ("a whole number", _whole, ("of", "index", "span_words", "matched_words")),
    (
        "a whole number or null",
        lambda v: v is None or _whole(v),
        ("line", "page", "near_miss_page"),
    ),
    ("a number or null", lambda v: v is None or _number(v), ("score", "near_miss_score")),
    ("true, false or null", lambda v: v is None or isinstance(v, bool), ("block_cites",)),
)


def _field_problem(findings: list[dict]) -> str | None:
    for kind, fits, names in _FIELDS:
        for name in names:
            if not all(fits(f[name]) for f in findings if name in f):
                return f"a finding's {name} is not {kind}"
    return None


def _shape_problem(draft: Path, data: object) -> str | None:
    """What every item builder assumes of a sidecar: an object, a list of finding objects whose
    fields have the types `_FIELDS` names. Anything else is absent, never half-read.
    """
    if not isinstance(data, dict):
        return "not a JSON object"
    findings = data.get("findings", [])
    if not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings):
        return "findings is not a list of objects"
    if not (data.get("universe") is None or isinstance(data["universe"], str)):
        return "universe is not text"
    problem = _field_problem(findings)
    if problem is not None:
        return problem
    if not review.filed_for(draft, data):
        return f"filed for {review.recorded_name(data)}, not {draft.name}"
    return None


def _read_style(draft: Path) -> StyleSource:
    # propose=False: the agenda never reads `proposed_language`, so the two extra Vale runs would
    # be waste.
    try:
        result = style_check.check(draft, propose=False)
    except ValueError as exc:
        # A broken `style_exceptions.toml` or `preferences.json` degrades to not run, with the
        # reason, rather than crashing or reading as "no findings" (#1187).
        return StyleSource(reason=str(exc))
    return StyleSource(available=True, partial=bool(result["vale_error"]), data=result)


def _read_drift(draft: Path) -> DriftSource:
    try:
        directory = dossier.dossier_dir(draft)
    except dossier.DossierError:
        return DriftSource()
    if not directory.is_dir():
        return DriftSource()
    report = dossier.drift(directory)
    return DriftSource(available=True, corpus_available=report.corpus_available, data=report)


def _read_recorded(draft: Path) -> RecordedSource:
    try:
        directory = dossier.dossier_dir(draft)
    except dossier.DossierError:
        return RecordedSource()
    if not directory.is_dir():
        return RecordedSource()
    return RecordedSource(available=True, data=recorded_but_uncited(draft))


def collect(
    draft: Path,
    refreshed: "dict[str, bool | None] | None" = None,
    errors: "dict[str, str] | None" = None,
) -> Sources:
    """`refreshed` and `errors` are `_refresh.refresh_aids`' maps under `--baseline`, else
    `None`.
    """
    aids = {aid: _read_aid_json(draft, aid) for aid in AID_NAMES}
    for aid, state in (refreshed or {}).items():
        aids[aid].refreshed = state
    for aid, error in (errors or {}).items():
        aids[aid].refresh_error = error
    read = aids["reader"].data
    findings, unshown = ([], "") if read is None else _reader_filed.open_now(draft, read)
    return Sources(
        aids=aids,
        style=_read_style(draft),
        drift=_read_drift(draft),
        recorded=_read_recorded(draft),
        accepted=_accept.load(draft),
        reader=findings,
        reader_unshown=unshown,
    )
