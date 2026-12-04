"""Every read view the page lists: its route, the CLI leaf it answers for,
and each query field's parameter in that leaf's generated spec. Data only:
tests/webapp/test_read_views.py proves each entry against the app and the
spec, and scripts/gen_schemas.py writes it to `read-views.json`."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True)
class ReadView:
    path: str
    leaf: str
    fields: Mapping[str, str]
    # A query field with no parameter in the leaf's spec, and why.
    only: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))

    def document(self) -> dict:
        return {
            "path": self.path,
            "leaf": self.leaf,
            "fields": dict(self.fields),
            "only": dict(self.only),
        }


def _same(*names: str) -> dict[str, str]:
    return {name: name for name in names}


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
    ReadView("/api/draft/gate", "draft gate", {"draft": "paths"}, {"book": BOOK_TEX}),
    ReadView("/api/draft/dossier/status", "draft dossier status", _same("all", "draft", "steps")),
    ReadView("/api/draft/dossier/versions", "draft dossier versions", _same("draft")),
    ReadView("/api/draft/dossier/sections", "draft dossier sections", _same("draft", "citekeys")),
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
    ReadView("/api/draft/dossier/list", "draft dossier list", {}),
    ReadView(
        "/api/draft/retrieve/search",
        "draft retrieve search",
        {"q": "query", **_same("k", "chars", "collection")},
    ),
    ReadView(
        "/api/draft/retrieve/evidence",
        "draft retrieve evidence",
        _same("query", "citekey", "chars", "windows"),
    ),
    ReadView("/api/draft/style", "draft style", {"drafts": "draft", "language": "language"}),
    ReadView("/api/draft/spec/show", "draft spec show", _same("book", "unit")),
    ReadView("/api/draft/spec/status", "draft spec status", _same("book", "pipeline", "all")),
    ReadView("/api/draft/spec/align", "draft spec align", _same("book")),
    ReadView(
        "/api/draft/unit/contract",
        "draft unit contract",
        {"book": "book", "unit": "unit", "sources": "source"},
    ),
    ReadView("/api/draft/unit/status", "draft unit status", _same("book")),
    ReadView("/api/draft/registry/check", "draft registry check", _same("book")),
    ReadView("/api/draft/registry/excerpt", "draft registry excerpt", _same("book", "unit")),
    ReadView("/api/draft/tldr/show", "draft tldr show", _same("citekey")),
    ReadView("/api/draft/figures", "draft figures", _same("citekey")),
    ReadView("/api/review/synthesis", "review synthesis", _same("draft", "unit")),
)
