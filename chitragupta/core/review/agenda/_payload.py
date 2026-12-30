"""What an agenda document's items, sources and records hold, as `_render.agenda_payload` builds
them.
"""

from typing import Literal, NotRequired, TypedDict, get_args

from chitragupta.core.review._baseline_form import baseline_form, baseline_union

# A backstop against a miscounting bug in the agenda-reviser loop, not a cost control.
PASS_BOUND = 3

# `_item.CLASSES` is read off this, in its order.
AgendaClass = Literal[
    "missing-citekey",
    "recorded-but-uncited",
    "verbatim-run",
    "prose",
    "reader-correction",
    "unsupported-claim",
    "claim-support",
    "uncited-claim",
    "misquoted",
    "reader-wording",
]

AlsoFlagged = TypedDict("AlsoFlagged", {"id": str, "class": AgendaClass})


class MissingCitekeyDetail(TypedDict):
    sections: list[str]
    corroborating_claims: NotRequired[list[str]]


class RecordedDetail(TypedDict):
    surfaces: list[str]


# Every value read off an aid's filed `.json` is `.get`: `None` when absent.
class VerbatimRunDetail(TypedDict):
    severity: Literal["long", "short"]
    verbatim_id: str | None
    also_flagged: NotRequired[list[AlsoFlagged]]


class ProseOccurrence(TypedDict):
    id: str
    line: int


class ProseDetail(TypedDict):
    message: str | None
    severity: str | None
    count: int | None
    occurrences: NotRequired[list[ProseOccurrence]]
    also_flagged: NotRequired[list[AlsoFlagged]]


class UnsupportedClaimDetail(TypedDict):
    band: str | None
    score: float | None
    claim: str
    provenance_id: str | None
    also_flagged: NotRequired[list[AlsoFlagged]]


class ClaimSupportDetail(TypedDict):
    score: float
    claim: str
    support_id: str | None
    also_flagged: NotRequired[list[AlsoFlagged]]


class UncitedClaimDetail(TypedDict):
    block_cites: bool | None
    uncited_id: str | None
    also_flagged: NotRequired[list[AlsoFlagged]]


class MisquotedDetail(TypedDict):
    near_miss_page: int | None
    near_miss_score: float | None
    quotation_id: str | None


class ReaderDetail(TypedDict):
    # Every card whose reader found it.
    cards: list[str]
    term: str | None
    # "other": the reader knows the term, and it means something else here.
    sense: Literal["other"] | None
    quote: str
    why: str
    fix: str
    also_flagged: NotRequired[list[AlsoFlagged]]


AgendaDetail = (
    MissingCitekeyDetail
    | RecordedDetail
    | VerbatimRunDetail
    | ProseDetail
    | UnsupportedClaimDetail
    | ClaimSupportDetail
    | UncitedClaimDetail
    | MisquotedDetail
    | ReaderDetail
)

AgendaItem = TypedDict(
    "AgendaItem",
    {
        "id": str,
        "class": AgendaClass,
        "section": str | None,
        "citekey": str | None,
        "line": int | None,
        "page": int | None,
        "end_page": int | None,
        "paragraph": int | None,
        "end_paragraph": int | None,
        "unattended": bool,
        "summary": str,
        "detail": AgendaDetail,
    },
)

# Classes no longer on the agenda; an older baseline holds them.
RetiredClass = Literal["uncited-source", "candidate"]


class CandidateDetail(TypedDict, total=False):
    queries: list[str]


class UncitedSourceDetail(TypedDict, total=False):
    coverage_id: str | None


BaselineItem = baseline_form(
    AgendaItem,
    "BaselineItem",
    ("id", "class"),
    {
        "class": Literal[get_args(AgendaClass) + get_args(RetiredClass)],
        "detail": baseline_union(AgendaDetail) | CandidateDetail | UncitedSourceDetail,
    },
)

StaleSpan = TypedDict(
    "StaleSpan",
    {"id": str, "class": AgendaClass, "section": str | None, "summary": str, "refused": str},
)

AcceptedRecord = TypedDict(
    "AcceptedRecord",
    {
        "id": str,
        "class": AgendaClass,
        "section": str | None,
        "citekey": str | None,
        "summary": str,
        "suppressed": bool,
    },
)


class AidFlags(TypedDict):
    available: bool
    stale: bool
    refreshed: bool | None
    refresh_error: str | None


class StyleFlags(TypedDict):
    available: bool
    partial: bool
    # Live occurrences the style preferences left out, so none is an item.
    silenced: int


class DriftFlags(TypedDict):
    available: bool
    corpus_available: bool


class AcceptedFlags(TypedDict):
    available: bool
    count: int


class AgendaSources(TypedDict):
    aids: dict[str, AidFlags]
    style: StyleFlags
    drift: DriftFlags
    accepted: AcceptedFlags
