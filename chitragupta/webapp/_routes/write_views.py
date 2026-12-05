"""Every write route the page offers: its route, the CLI leaf it answers
for, each body field's parameter in that leaf's generated spec, the
button's words, and the payload keys (a dotted path into a nested one)
that name a file `GET /api/output` serves. Data only:
tests/webapp/test_write_views.py proves each entry against its route and
spec, and scripts/gen_schemas.py writes `documents()` to
`write-views.json`."""

from collections.abc import Mapping
from dataclasses import dataclass

from chitragupta.webapp._routes import (
    book_authored,
    draft_authored,
    draft_writes,
    project_authored,
    project_writes,
    retrieve_authored,
    review_writes,
)


@dataclass(frozen=True)
class WriteView:
    path: str
    leaf: str
    label: str
    fields: Mapping[str, str]
    files: tuple[str, ...] = ()
    # Drawn as a second button on the read view of the same leaf, which
    # sends that view's values the route takes; otherwise its own entry.
    beside: bool = False
    # A tier-4 route: the page posts it only through its confirmation.
    confirm: bool = False

    def document(self, unprinted: tuple[str, ...]) -> dict:
        return {
            "path": self.path,
            "leaf": self.leaf,
            "label": self.label,
            "fields": dict(self.fields),
            "only": {},
            "single": [],
            "optional": [],
            "files": list(self.files),
            "unprinted": list(unprinted),
            "beside": self.beside,
            "confirm": self.confirm,
        }


def _same(*names: str) -> dict[str, str]:
    return {name: name for name in names}


FILED = "File the report"
FILES = ("written",)
RENDER_FIELDS = ("documentclass", "fontsize", "papersize", "margin", "csl")
LOOK_FILES = ("look.pdf", "look.png", "page.png", "pdf")


def _aid(aid: str, leaf: str, *names: str) -> WriteView:
    return WriteView(
        f"/api/review/{aid}/write", leaf, FILED, _same("draft", *names, "formats"), FILES, True
    )


VIEWS = (
    WriteView(
        "/api/draft/render",
        "draft render",
        "Render",
        {
            "input_path": "input",
            **_same("output_format", *RENDER_FIELDS),
            **_same("collapse_citations", "fragment", "index_terms"),
        },
        ("output",),
    ),
    WriteView(
        "/api/draft/evidence",
        "draft evidence",
        "Write the evidence sidecar",
        {"draft": "input", "output_format": "output_format"},
        ("path",),
    ),
    WriteView(
        "/api/draft/diff", "draft diff", "Write the change report", _same("draft", "against")
    ),
    WriteView(
        "/api/draft/diff/redline",
        "draft diff",
        "Redline",
        _same("draft", "against"),
        ("redline",),
    ),
    WriteView(
        "/api/draft/dossier/sections/write",
        "draft dossier sections",
        "Write sections.md",
        _same("draft"),
        beside=True,
    ),
    WriteView(
        "/api/draft/dossier/export",
        "draft dossier export",
        "Export",
        _same("names", "with_rendered"),
        ("archive",),
    ),
    WriteView("/api/draft/registry/build", "draft registry build", "Build", _same("book")),
    WriteView(
        "/api/draft/registry/build/back-matter",
        "draft registry build",
        "Build the back matter",
        _same("book", "glossary", "notation", "index"),
    ),
    WriteView(
        "/api/draft/registry/index", "draft registry index", "Build the index", _same("book", "idx")
    ),
    WriteView(
        "/api/review/provenance",
        "review provenance",
        FILED,
        _same("draft", "formats"),
        FILES,
        True,
    ),
    _aid("verbatim/scan", "review verbatim scan", "min_run", "gap", "limit"),
    _aid("coverage", "review coverage", "queries", "k"),
    _aid("synthesis", "review synthesis", "unit"),
    _aid("figure", "review figure"),
    _aid("uncited", "review uncited", "genre"),
    _aid("quotation", "review quotation"),
    _aid("support", "review support"),
    _aid("union", "review union"),
    WriteView("/api/review/agenda", "review agenda", FILED, _same("draft", "formats"), FILES, True),
    WriteView(
        "/api/review/agenda/baseline",
        "review agenda",
        "Recheck against a baseline",
        _same("draft", "baseline", "formats"),
        FILES,
    ),
    WriteView("/api/review/digest", "review digest", FILED, _same("draft", "formats"), FILES, True),
    WriteView(
        "/api/review/digest/baseline",
        "review digest",
        "Recheck against a baseline",
        _same("draft", "baseline", "formats"),
        FILES,
    ),
    WriteView(
        "/api/corpus/discover/out",
        "corpus discover",
        "Write the overview",
        _same("out", "phrase", "paper", "why", "groups", "compare", "hops", "clusters")
        | _same("inflation", "path", "family", "k", "origins"),
    ),
    WriteView("/api/figure/look", "figure look", "Look", _same("figure"), LOOK_FILES),
    WriteView(
        "/api/figure/look/draft",
        "figure look",
        "Look in the draft",
        _same("figure", "draft"),
        LOOK_FILES,
    ),
)


def _asks(path: str, leaf: str, label: str, *names: str) -> WriteView:
    return WriteView(path, leaf, label, _same(*names), confirm=True)


AUTHORED = (
    _asks("/api/draft/dossier/init", "draft dossier init", "Create the dossier", "draft", "genre"),
    _asks(
        "/api/draft/dossier/init/outline",
        "draft dossier init",
        "Create the dossier and its outline",
        "draft",
        "genre",
    ),
    _asks("/api/draft/dossier/skeleton", "draft dossier skeleton", "Write the outline", "draft"),
    _asks(
        "/api/draft/dossier/mark-revision",
        "draft dossier mark-revision",
        "Mark a revision",
        "draft",
        "label",
    ),
    _asks("/api/draft/dossier/snapshot", "draft dossier snapshot", "Snapshot", "draft", "label"),
    _asks("/api/draft/dossier/stamp", "draft dossier stamp", "Stamp", "draft"),
    _asks("/api/draft/dossier/apply-renames", "draft dossier apply-renames", "Apply", "draft"),
    WriteView(
        "/api/draft/dossier/prune/apply",
        "draft dossier prune",
        "Prune",
        {"draft": "draft", "citekeys": "citekey"},
        confirm=True,
    ),
    WriteView(
        "/api/draft/references",
        "draft references",
        "Write the references",
        {"draft": "input", "heading": "heading"},
        confirm=True,
    ),
    _asks(
        "/api/draft/dossier/set-language",
        "draft dossier set-language",
        "Set the language",
        "draft",
        "language",
    ),
    _asks(
        "/api/draft/dossier/acronyms-suggest/apply",
        "draft dossier acronyms-suggest",
        "Add the acronyms",
        "draft",
    ),
    _asks("/api/draft/dossier/restore/force", "draft dossier restore", "Restore", "archive"),
    _asks(
        "/api/draft/retrieve/search/log",
        "draft retrieve search",
        "Search and log",
        *("query", "log", "k", "chars", "unit", "collection", "y_prev", "origin"),
    ),
    _asks(
        "/api/draft/retrieve/evidence/log",
        "draft retrieve evidence",
        "Read evidence and log",
        *("query", "citekey", "log", "chars", "windows", "origin"),
    ),
    _asks("/api/draft/spec/init", "draft spec init", "Start the book", "book", "title", "author"),
    _asks("/api/draft/spec/seed", "draft spec seed", "Seed the chapters", "book", "genre"),
    _asks("/api/review/agenda/accept", "review agenda", "Accept findings", "draft", "accept"),
    _asks("/api/figure/sync/write", "figure sync", "Sync the figures", "paths"),
    _asks("/api/figure/new", "figure new", "Draw the figure", "figures_dir", "name", "layout"),
    _asks("/api/draft/spec/sign", "draft spec sign", "Sign the outline", "book", "by"),
    WriteView(
        "/api/draft/unit/accept",
        "draft unit accept",
        "Accept",
        {"book": "book", "unit": "unit", "sources": "source"},
        confirm=True,
    ),
)

MODULES = (
    draft_writes,
    review_writes,
    project_writes,
    draft_authored,
    book_authored,
    retrieve_authored,
    project_authored,
)
# The CLI reads a summary from stdin, so its leaf's spec has no field for it: the
# Paper pane's Write summary sends it, and the Commands screen lists no form.
NO_FORM = frozenset({"/api/draft/tldr/write"})


def documents() -> list[dict]:
    routes = {route.path: route for module in MODULES for route in module.ROUTES}
    return [view.document(routes[view.path].unprinted) for view in (*VIEWS, *AUTHORED)]
