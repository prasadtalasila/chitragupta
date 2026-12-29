"""Every read view the page lists, with the CLI leaf it answers for and each query field's parameter
in that leaf's generated spec. Data only: scripts/gen_schemas.py writes it to `read-views.json`.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from chitragupta.webapp._routes._write_view import same as _same


@dataclass(frozen=True)
class ReadView:
    path: str
    leaf: str
    fields: Mapping[str, str]
    # A query field with no parameter in the leaf's spec, and why.
    only: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    # A query field the route takes once although its parameter repeats.
    single: tuple[str, ...] = ()
    # The route lets the field be left out although its parameter is required: another field (in
    # `only`) can stand in for it.
    optional: tuple[str, ...] = ()

    def document(self) -> dict:
        return {
            "path": self.path,
            "leaf": self.leaf,
            "fields": dict(self.fields),
            "only": dict(self.only),
            "single": list(self.single),
            "optional": list(self.optional),
        }


BOOK_TEX = "Gates the book.tex in the book's rendered mirror; the CLI names that file instead."

VIEWS = (
    ReadView(
        "/api/corpus/ledger",
        "corpus ledger",
        {
            "list": "list",
            **_same("status", "collection", "citekey", "collections", "find"),
            "in": "field",
            **_same("author", "sort", "desc", "grouped", "limit"),
        },
    ),
    ReadView("/api/corpus/topics", "corpus topics", _same("topic")),
    ReadView(
        "/api/corpus/discover",
        "corpus discover",
        _same(
            "phrase",
            "paper",
            "why",
            "groups",
            "compare",
            "hops",
            "clusters",
            "inflation",
            "path",
            "family",
            "k",
            "origins",
            "min_papers",
            "around",
            "steps",
            "limit",
        ),
    ),
    ReadView(
        "/api/corpus/citations",
        "corpus citations",
        {
            "filter": "filters",
            **_same("find", "missing", "influential", "fields", "paper", "sort", "desc"),
            **_same("around", "direction", "min_cited_by", "min_cites", "limit"),
        },
    ),
    ReadView("/api/draft/paper", "draft paper", _same("citekey", "passage", "page", "at", "words")),
    ReadView("/api/corpus/pdf", "corpus pdf", _same("citekey")),
    ReadView(
        "/api/draft/gate",
        "draft gate",
        {"draft": "paths"},
        {"book": BOOK_TEX},
        single=("draft",),
        optional=("draft",),
    ),
    ReadView("/api/draft/dossier/status", "draft dossier status", _same("all", "draft", "steps")),
    ReadView("/api/draft/dossier/versions", "draft dossier versions", _same("draft")),
    ReadView("/api/draft/dossier/backups", "draft dossier backups", _same("draft")),
    ReadView("/api/draft/dossier/upkeep", "draft dossier upkeep", _same("draft", "job")),
    ReadView("/api/draft/dossier/sections", "draft dossier sections", _same("draft", "citekeys")),
    ReadView("/api/draft/dossier/points", "draft dossier points", _same("draft")),
    ReadView("/api/draft/dossier/outline", "draft dossier outline", _same("draft", "check")),
    ReadView(
        "/api/draft/dossier/brief",
        "draft dossier brief",
        _same("draft", "citekeys", "section", "check"),
    ),
    ReadView(
        "/api/draft/dossier/acronyms-suggest", "draft dossier acronyms-suggest", _same("draft")
    ),
    ReadView(
        "/api/draft/dossier/check-evidence",
        "draft dossier check-evidence",
        _same("draft", "score"),
    ),
    ReadView(
        "/api/draft/dossier/discover",
        "draft dossier discover",
        _same(
            "query",
            "paper",
            "title",
            "draft",
            "contested",
            "topic",
            "topics",
            "verdict",
            "group_by",
            "limit",
        ),
    ),
    ReadView("/api/draft/dossier/list", "draft dossier list", {}),
    ReadView(
        "/api/draft/retrieve/search",
        "draft retrieve search",
        {"q": "query", **_same("k", "chars", "unit", "collection")},
    ),
    ReadView(
        "/api/draft/retrieve/evidence",
        "draft retrieve evidence",
        _same("query", "citekey", "chars", "windows"),
    ),
    ReadView("/api/draft/style", "draft style", {"drafts": "draft", "language": "language"}),
    ReadView("/api/draft/spec/show", "draft spec show", _same("book", "unit", "text")),
    ReadView("/api/draft/spec/status", "draft spec status", _same("book", "pipeline", "all")),
    ReadView("/api/draft/spec/align", "draft spec align", _same("book")),
    ReadView(
        "/api/draft/unit/contract",
        "draft unit contract",
        {"book": "book", "unit": "unit", "sources": "source"},
    ),
    ReadView("/api/draft/unit/status", "draft unit status", _same("book")),
    ReadView("/api/draft/book/status", "draft book status", _same("book")),
    ReadView("/api/draft/registry/check", "draft registry check", _same("book")),
    ReadView("/api/draft/registry/excerpt", "draft registry excerpt", _same("book", "unit")),
    ReadView("/api/draft/tldr/show", "draft tldr show", _same("citekey")),
    ReadView("/api/draft/figures", "draft figures", _same("citekey")),
    ReadView("/api/draft/dossier/style", "draft dossier style", _same("draft")),
    ReadView("/api/draft/style-notes/show", "draft style-notes show", _same("citekey")),
    ReadView("/api/draft/tokens/show", "draft tokens show", _same("draft", "by")),
    ReadView("/api/review/activity", "review activity", _same("since", "draft", "stale", "limit")),
    ReadView("/api/review/results", "review results", _same("draft", "aid")),
    ReadView("/api/review/provenance", "review provenance", _same("draft")),
    ReadView("/api/review/sources", "review sources", _same("draft")),
    ReadView("/api/review/candidates", "review candidates", _same("draft")),
    ReadView("/api/review/uncited-cards", "review uncited-cards", _same("draft", "genre")),
    ReadView("/api/review/verbatim-cards", "review verbatim-cards", _same("draft")),
    ReadView(
        "/api/review/verbatim/overlap",
        "review verbatim overlap",
        _same("draft", "citekey", "n"),
    ),
    ReadView(
        "/api/review/verbatim/scan",
        "review verbatim scan",
        _same("draft", "min_run", "gap", "limit"),
    ),
    ReadView("/api/review/verbatim/recheck", "review verbatim recheck", _same("draft", "baseline")),
    ReadView("/api/review/verbatim/locate", "review verbatim locate", _same("citekey", "phrases")),
    ReadView("/api/review/coverage", "review coverage", _same("draft", "queries", "k")),
    ReadView("/api/review/synthesis", "review synthesis", _same("draft", "unit")),
    ReadView("/api/review/figure", "review figure", _same("draft")),
    ReadView("/api/review/uncited", "review uncited", _same("draft", "genre")),
    ReadView("/api/review/quotation", "review quotation", _same("draft")),
    ReadView("/api/review/support", "review support", _same("draft")),
    ReadView("/api/review/union", "review union", _same("draft")),
    ReadView("/api/review/authorship", "review authorship", _same("draft")),
    ReadView("/api/review/agenda", "review agenda", _same("draft")),
    ReadView("/api/review/digest", "review digest", _same("draft")),
    ReadView("/api/review/reader", "review reader", _same("draft")),
    ReadView("/api/review/reader/brief", "review reader", _same("draft", "card", "alone")),
    ReadView("/api/profile/card/list", "profile card list", {}),
    ReadView("/api/profile/card/show", "profile card show", _same("name")),
    ReadView("/api/profile/card/check", "profile card check", _same("name")),
    ReadView("/api/doctor", "doctor", {}),
    ReadView("/api/figure/list", "figure list", _same("draft")),
    ReadView("/api/figure/sync/check", "figure sync", _same("paths")),
    ReadView("/api/figure/check", "figure check", _same("figure", "page", "width", "layout")),
)
