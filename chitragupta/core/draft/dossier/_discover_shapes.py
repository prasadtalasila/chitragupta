"""The rows `dossier discover` prints, one shape per view, so the schema
names every key. `path` is filled in once the rows are built."""

from typing import NotRequired, TypedDict


class TopicRef(TypedDict):
    label: str
    score: float


class JudgementEntry(TypedDict):
    verdict: str
    relevance: str
    claim: str
    query: str
    reason: str
    file: str
    line: int


class CitationEntry(TypedDict):
    section: str
    line: int
    text: str


class PaperRow(TypedDict):
    draft: str
    citekey: str
    in_ledger: bool | None
    title: str | None
    topics: list[TopicRef]
    verdicts: list[str]
    judgements: list[JudgementEntry]
    citations: list[CitationEntry]
    path: NotRequired[str | None]


class DraftRow(TypedDict):
    draft: str
    citekey: str
    in_ledger: bool | None
    verdicts: list[str]
    reasons: list[str]
    cited: bool
    sections: list[str]
    title: str | None
    judgements: list[JudgementEntry]
    citations: list[CitationEntry]
    path: NotRequired[str | None]


class KeptEntry(TypedDict):
    draft: str
    relevance: str
    claim: str
    file: str
    line: int
    citations: list[CitationEntry]
    path: NotRequired[str | None]


class RejectedEntry(TypedDict):
    draft: str
    query: str
    reason: str
    file: str
    line: int
    path: NotRequired[str | None]


class ContestedRow(TypedDict):
    citekey: str
    in_ledger: bool | None
    title: str | None
    drafts: list[str]
    across_drafts: bool
    kept: list[KeptEntry]
    rejected: list[RejectedEntry]


class FindRow(TypedDict):
    kind: str
    draft: str
    citekey: str
    in_ledger: bool | None
    body: str
    rank: float
    path: NotRequired[str | None]


class DraftRef(TypedDict):
    draft: str
    path: NotRequired[str | None]


class TopicRow(TypedDict):
    topic: str
    citekey: str
    score: float
    in_ledger: bool | None
    kept: list[DraftRef]
    rejected: list[DraftRef]
    cited: list[DraftRef]
    used: bool
    unused: bool


class TopicsRow(TypedDict):
    topic: str
    members: int
    used: int
    rejected: int
    unused: int


class Filters(TypedDict):
    paper: str | None
    title: str | None
    draft: str | None
    topic: str | None
    verdict: str | None
    query: str | None
    group_by: str


class Summary(TypedDict):
    drafts: int
    papers: int
    kept: int
    rejected: int
    cited: int
    citations: int


class GapRow(TypedDict):
    draft: str
    file: str
    line: int
    why: str


Row = PaperRow | DraftRow | ContestedRow | FindRow | TopicRow | TopicsRow
