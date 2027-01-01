"""The drafting layer's read views. None takes a flag that writes (`write`, `apply`, `log`,
`origin`).
"""

from typing import Annotated, Literal

from pydantic import Field

from chitragupta.core.draft.dossier._acronyms import build_dossier_acronyms_suggest
from chitragupta.core.draft.dossier.archive.backups import build_dossier_backups
from chitragupta.core.draft.dossier._brief import build_dossier_brief
from chitragupta.core.draft.dossier.discover import build_dossier_discover
from chitragupta.core.draft.dossier._evidence_check import build_dossier_check_evidence
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.style.learnt import build_dossier_style
from chitragupta.core.draft.dossier._upkeep import JOBS, build_dossier_upkeep
from chitragupta.core.draft.dossier._versions_commands import (
    NOT_YET_PRINTED,
    build_dossier_versions,
)
from chitragupta.core.draft.registry._commands import build_registry_check, build_registry_excerpt
from chitragupta.core.draft.retrieve import build_retrieve_evidence
from chitragupta.core.draft.spec._align import build_spec_align
from chitragupta.core.draft.style.check import build_style
from chitragupta.core.draft.style.notes import build_style_notes_show
from chitragupta.core.draft.style.spelling.actions import build_style_suggest, build_style_words
from chitragupta.core.draft.unit._commands import build_unit_contract
from chitragupta.core.tokens._show import build_tokens_show
from chitragupta.webapp._paths import confined
from chitragupta.webapp._queue import Cost
from chitragupta.webapp._routes._reads import (
    Book,
    Count,
    Draft,
    Many,
    Query,
    ReadRoute,
    Some,
    Text,
    book,
    draft,
    given,
)

MAX_CHARS = 20_000


class Backups(Query):
    draft: Text | None = None


class Suggest(Query):
    word: Text
    draft: Text | None = None


class Sections(Draft):
    citekeys: bool = False


class Brief(Draft):
    citekeys: Many = ()
    section: Text | None = None
    check: bool = False


class Evidence(Draft):
    score: bool = False


class Upkeep(Draft):
    job: Literal[tuple(JOBS)] | None = None  # type: ignore[valid-type]


class Discover(Query):
    query: Text | None = None
    paper: Text | None = None
    title: Text | None = None
    draft: Text | None = None
    contested: bool = False
    topic: Text | None = None
    topics: bool = False
    verdict: Literal["kept", "rejected", "cited", "contested"] | None = None
    group_by: Literal["paper", "draft", "topic"] | None = None
    limit: Count | None = None


class Passages(Query):
    query: Text
    citekey: Text
    chars: Annotated[int, Field(ge=1, le=MAX_CHARS)] | None = None
    windows: Count | None = None


class Style(Query):
    drafts: Some
    language: Text | None = None


class Citekey(Query):
    citekey: Text


class Tokens(Query):
    draft: Text | None = None
    by: Literal["draft", "skill", "harness", "session"] | None = None


class Unit(Book):
    unit: Text


class Contract(Unit):
    sources: Many = ()


ROUTES = (
    ReadRoute(
        "/api/draft/dossier/points",
        Draft,
        build_dossier_points,
        lambda q: {"draft": draft(q)},
    ),
    ReadRoute(
        "/api/draft/dossier/versions",
        Draft,
        build_dossier_versions,
        lambda q: {"draft": draft(q), "as_json": True},
        NOT_YET_PRINTED,
    ),
    ReadRoute(
        "/api/draft/dossier/backups",
        Backups,
        build_dossier_backups,
        lambda q: {"draft": q.draft and confined(q.draft, "draft")},
    ),
    ReadRoute(
        "/api/draft/dossier/sections",
        Sections,
        build_dossier_sections,
        lambda q: {"draft": draft(q), "citekeys": q.citekeys},
    ),
    ReadRoute(
        "/api/draft/dossier/brief",
        Brief,
        build_dossier_brief,
        lambda q: {
            "draft": draft(q),
            "citekeys": list(q.citekeys),
            "section": q.section,
            "check": q.check,
        },
    ),
    ReadRoute(
        "/api/draft/dossier/acronyms-suggest",
        Draft,
        build_dossier_acronyms_suggest,
        lambda q: {"draft": draft(q)},
    ),
    ReadRoute(
        "/api/draft/dossier/check-evidence",
        Evidence,
        build_dossier_check_evidence,
        lambda q: {"draft": draft(q), "score": q.score},
    ),
    ReadRoute(
        "/api/draft/dossier/upkeep",
        Upkeep,
        build_dossier_upkeep,
        lambda q: {"draft": draft(q), "job": q.job},
    ),
    ReadRoute(
        "/api/draft/dossier/discover",
        Discover,
        build_dossier_discover,
        lambda q: {
            "query": q.query,
            "paper": q.paper,
            "title": q.title,
            "draft": q.draft,
            "contested": q.contested,
            "topic": q.topic,
            "topics": q.topics,
            "verdict": q.verdict,
            "group_by": q.group_by,
            **given(limit=q.limit),
        },
    ),
    ReadRoute(
        "/api/draft/retrieve/evidence",
        Passages,
        build_retrieve_evidence,
        lambda q: {
            "query": q.query,
            "citekey": q.citekey,
            **given(chars=q.chars, windows=q.windows),
        },
    ),
    ReadRoute(
        "/api/draft/style",
        Style,
        build_style,
        lambda q: {"drafts": [confined(d, "drafts") for d in q.drafts], "language": q.language},
        renamed={"drafts": "draft"},
    ),
    ReadRoute(
        "/api/draft/style/suggest",
        Suggest,
        build_style_suggest,
        lambda q: {"word": q.word, "draft": confined(q.draft, "draft") if q.draft else None},
        # Never the core thread: a card is opened while a style run holds it.
        cost=Cost.QUICK,
    ),
    ReadRoute("/api/draft/style/words", Query, build_style_words, lambda q: {}),
    ReadRoute(
        "/api/draft/dossier/style",
        Draft,
        build_dossier_style,
        lambda q: {"draft": draft(q), "check": True},
    ),
    ReadRoute(
        "/api/draft/style-notes/show",
        Citekey,
        build_style_notes_show,
        lambda q: {"citekey": q.citekey},
    ),
    ReadRoute(
        "/api/draft/tokens/show",
        Tokens,
        build_tokens_show,
        lambda q: {"draft": q.draft, "by": q.by or "draft"},
    ),
    ReadRoute("/api/draft/spec/align", Book, build_spec_align, lambda q: {"book": book(q)}),
    ReadRoute(
        "/api/draft/unit/contract",
        Contract,
        build_unit_contract,
        lambda q: {"book": book(q), "unit": q.unit, "sources": list(q.sources)},
        renamed={"sources": "source"},
    ),
    ReadRoute("/api/draft/registry/check", Book, build_registry_check, lambda q: {"book": book(q)}),
    ReadRoute(
        "/api/draft/registry/excerpt",
        Unit,
        build_registry_excerpt,
        lambda q: {"book": book(q), "unit": q.unit},
    ),
)
