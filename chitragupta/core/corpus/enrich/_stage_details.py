"""What each stage's `detail` holds, as `stages.STAGE_FUNCS` return it."""

from typing import TypedDict


class StageSkipped(TypedDict):
    reason: str


class TopicModelDetail(TypedDict):
    n_docs: int
    assignments: dict[str, int]


class KeywordsDetail(TypedDict):
    documents: int
    with_declaration: int
    phrases: int
    path: str


class SeedTopicsDetail(TypedDict):
    n_docs: int
    matched: dict[str, int]
    unmatched: int


class ConvergeDetail(TypedDict):
    n_docs: int
    seed_named: int
    emergent: int
    uncovered: int


class TopicGraphDetail(TypedDict):
    n_topics: int
    overlap_edges: int
    semantic_edges: int


# A string is a stage that raised, or docling's one reason for skipping
# every document; docling's map is citekey to status, embed's citekey to
# chunks.
StageDetail = (
    str
    | dict[str, str]
    | dict[str, int]
    | StageSkipped
    | TopicModelDetail
    | KeywordsDetail
    | SeedTopicsDetail
    | ConvergeDetail
    | TopicGraphDetail
)
