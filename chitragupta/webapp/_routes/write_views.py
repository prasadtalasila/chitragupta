"""Every write route the page offers: its CLI leaf, each body field's parameter in that leaf's
generated spec, the button's words, and the payload keys (a dotted path into a nested one) that name
a file `GET /api/output` serves. Data only: scripts/gen_schemas.py writes `documents()` to
`write-views.json`.
"""

from chitragupta.webapp._routes import (
    book_authored,
    declare_authored,
    draft_authored,
    draft_writes,
    init_draft_authored,
    profile_cards,
    reader_known,
    project_authored,
    project_writes,
    retrieve_authored,
    review_writes,
    skeleton_authored,
    style_authored,
)
from chitragupta.webapp._routes._write_view import WriteView, same as _same
from chitragupta.webapp._routes.authored_views import AUTHORED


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
            **_same("collapse_citations", "fragment", "index_terms", "omit_solutions"),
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
        "/api/draft/diff",
        "draft diff",
        "Write the change report",
        _same("draft", "against"),
        ("report_file",),
    ),
    WriteView(
        "/api/draft/diff/redline",
        "draft diff",
        "Redline",
        _same("draft", "against"),
        ("redline", "report_file"),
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
        _same("names", "with_rendered", "at"),
        ("archive",),
    ),
    WriteView("/api/draft/registry/build", "draft registry build", "Build", _same("book")),
    WriteView(
        "/api/draft/registry/build/back-matter",
        "draft registry build",
        "Build the back matter",
        _same("book", "glossary", "notation", "index", "solutions"),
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
    WriteView(
        "/api/review/provenance/recheck",
        "review provenance",
        "Check the changed sentences",
        _same("draft"),
        FILES,
        True,
    ),
    WriteView(
        "/api/review/uncited/refile",
        "review uncited",
        "Re-file the uncited report",
        _same("draft"),
        FILES,
        True,
    ),
    WriteView(
        "/api/review/verbatim/refile",
        "review verbatim scan",
        "Re-file the verbatim report",
        _same("draft"),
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
    _aid("authorship", "review authorship"),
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
        | _same("inflation", "path", "family", "k", "origins", "min_papers")
        | _same("around", "steps", "limit"),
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


MODULES = (
    draft_writes,
    review_writes,
    project_writes,
    draft_authored,
    book_authored,
    retrieve_authored,
    project_authored,
    style_authored,
    init_draft_authored,
    declare_authored,
    skeleton_authored,
    profile_cards,
    reader_known,
)
# The CLI reads these from stdin, so the leaf's spec has no field for them and the Commands screen
# lists no form.
NO_FORM = frozenset(
    {"/api/draft/tldr/write", "/api/draft/style-notes/write", "/api/draft/spec/write"}
)


def documents() -> list[dict]:
    routes = {route.path: route for module in MODULES for route in module.ROUTES}
    return [view.document(routes[view.path].unprinted) for view in (*VIEWS, *AUTHORED)]
