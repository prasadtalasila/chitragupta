"""Asking the corpus a question: papers and passages, a summary, and what a person keeps."""

from chitragupta.core.draft.query._papers import QueryPaper, papers_of
from chitragupta.core.draft.query._run import QueryRunPayload, build_query_run
from chitragupta.core.draft.query._saved import (
    QueryDeletedPayload,
    QueryListPayload,
    QueryShowPayload,
    build_query_delete,
    build_query_list,
    build_query_show,
    build_query_summary,
)
from chitragupta.core.draft.query._send import QuerySendPayload, build_query_send

__all__ = [
    "QueryDeletedPayload",
    "QueryListPayload",
    "QueryPaper",
    "QueryRunPayload",
    "QuerySendPayload",
    "QueryShowPayload",
    "build_query_delete",
    "build_query_list",
    "build_query_run",
    "build_query_send",
    "build_query_show",
    "build_query_summary",
    "papers_of",
]
