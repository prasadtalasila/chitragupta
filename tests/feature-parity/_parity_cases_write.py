from _parity_cases import Case
from _parity_project import (
    BOOK,
    BOOK_TEX,
    BOOK_UNIT,
    CHAPTER,
    CURRENT,
    STALE,
    SURVEY,
    TRUST,
    TUTORIAL,
)

RENDER = "/api/draft/render"
SECTIONS = "/api/draft/dossier/sections/write"
EVIDENCE = "/api/draft/evidence"
DIFF = "/api/draft/diff"
REDLINE = "/api/draft/diff/redline"
EARLIER = "content/rendered/dt-overview/survey.md"

MISSING = "content/drafts/dt-overview/missing.md"
LOOSE = "notes.md"


def _post(row, path, request, *argv, **extra):
    return Case(row=row, method="POST", path=path, request=request, argv=argv, **extra)


def _render(request, *argv, **extra):
    return _post(39, RENDER, request, "draft", "render", *argv, **extra)


def _md(draft, **extra):
    return _render({"input_path": draft, "output_format": "md"}, draft, "--format", "md", **extra)


RENDER_CASES = (
    _md(SURVEY),
    *(
        _render({"input_path": SURVEY, "output_format": f}, SURVEY, "--format", f, pandoc=True)
        for f in ("tex", "docx")
    ),
    _md(TRUST, pandoc=True),
    _render(
        {"input_path": SURVEY, "output_format": "tex", "fragment": True},
        *(SURVEY, "--format", "tex", "--fragment"),
        pandoc=True,
    ),
    _render({"input_path": SURVEY}, SURVEY, slow=True),
    _md(MISSING, status=404),
    _md(LOOSE, setup="loose", status=403),
    _md(SURVEY, setup="no_ledger", status=409),
    _md(SURVEY, setup="corpus_changed", status=422),
    _render(
        {"input_path": SURVEY, "output_format": "tex"},
        *(SURVEY, "--format", "tex"),
        setup="no_tools",
        status=503,
    ),
)


def _sections(draft, **extra):
    argv = ("draft", "dossier", "sections", draft, "--citekeys", "--write")
    return _post(20, SECTIONS, {"draft": draft}, *argv, **extra)


def _evidence(draft, *flags, **extra):
    request = {"draft": draft, **({"output_format": flags[1]} if flags else {})}
    return _post(38, EVIDENCE, request, "draft", "evidence", draft, *flags, **extra)


def _diff(draft, against=None, **extra):
    request = {"draft": draft, **({"against": against} if against else {})}
    flags = ("--against", against) if against else ()
    return _post(59, DIFF, request, "draft", "diff", draft, *flags, **extra)


DRAFT_CASES = (
    _sections(SURVEY),
    _sections(MISSING, status=404),
    _evidence(SURVEY),
    _evidence(SURVEY, "--format", "tex", pandoc=True),
    _evidence(SURVEY, "--format", "pdf", slow=True),
    _evidence(MISSING, status=404),
    _evidence(SURVEY, setup="no_ledger", status=409),
    _diff(SURVEY, EARLIER),
    _diff(SURVEY, status=422),
    _diff(SURVEY, "3", status=422),
    _diff(LOOSE, EARLIER, setup="loose", status=422),
    _diff(MISSING, status=422),
    _post(
        60,
        REDLINE,
        {"draft": SURVEY, "against": EARLIER},
        *("draft", "diff", SURVEY, "--against", EARLIER, "--format", "pdf"),
        slow=True,
    ),
)

AGENDA = "content/review/dt-overview/survey.agenda.json"
COVERAGE_JSON = "content/review/dt-overview/survey.coverage.json"
DIGEST = "content/review/dt-overview/survey.digest.json"


def _review(row, path, request, *argv, formats=("md",), **extra):
    request = {"formats": list(formats), **request}
    flags = ("--formats", ",".join(formats))
    return _post(row, f"/api/review/{path}", request, "review", *argv, *flags, **extra)


def _filed(row, aid, draft, **extra):
    return _review(row, f"{aid}/write", {"draft": draft}, aid, draft, "--write", **extra)


REVIEW_CASES = (
    _review(61, "provenance", {"draft": SURVEY}, "provenance", SURVEY),
    _review(61, "provenance", {"draft": MISSING}, "provenance", MISSING, status=404),
    _post(
        61,
        "/api/review/provenance/recheck",
        {"draft": SURVEY},
        *("review", "provenance", SURVEY, "--recheck"),
    ),
    _review(
        64,
        "verbatim/scan/write",
        {"draft": TUTORIAL, "min_run": 8, "gap": 0, "limit": 2},
        *("verbatim", "scan", TUTORIAL, "--min-run", "8", "--gap", "0", "--limit", "2"),
        "--write",
    ),
    _review(
        64,
        "verbatim/scan/write",
        {"draft": SURVEY, "min_run": 4},
        *("verbatim", "scan", SURVEY, "--min-run", "4", "--write"),
        status=400,
    ),
    _review(64, "verbatim/scan/write", {"draft": SURVEY}, "verbatim", "scan", SURVEY, "--write"),
    _review(
        68,
        "coverage/write",
        {"draft": CHAPTER, "queries": ["staleness", "synchronisation"], "k": 2},
        *("coverage", CHAPTER, "--query", "staleness", "--query", "synchronisation"),
        *("--k", "2", "--write"),
    ),
    _review(
        70,
        "synthesis/write",
        {"draft": SURVEY, "unit": "section"},
        *("synthesis", SURVEY, "--unit", "section", "--write"),
    ),
    *(
        _filed(row, aid, d)
        for row, aid in ((72, "figure"), (76, "quotation"), (78, "support"))
        for d in (SURVEY, TRUST)
    ),
    _review(
        74,
        "uncited/write",
        {"draft": SURVEY, "genre": "tutorial"},
        *("uncited", SURVEY, "--genre", "tutorial", "--write"),
    ),
    _post(
        74,
        "/api/review/uncited/refile",
        {"draft": SURVEY},
        *("review", "uncited", SURVEY, "--formats", "md", "--write"),
    ),
    _post(
        64,
        "/api/review/verbatim/refile",
        {"draft": SURVEY},
        *("review", "verbatim", "scan", SURVEY, "--lexical", "--write"),
    ),
    _filed(80, "union", BOOK_TEX),
    _filed(80, "union", BOOK_UNIT, status=400),
    _filed(122, "authorship", SURVEY),
    _review(81, "agenda", {"draft": SURVEY}, "agenda", SURVEY),
    _review(81, "agenda", {"draft": TUTORIAL}, "agenda", TUTORIAL, formats=("md", "tex")),
    _review(
        82,
        "agenda/baseline",
        {"draft": SURVEY, "baseline": AGENDA},
        *("agenda", SURVEY, "--baseline", AGENDA),
    ),
    _review(
        82,
        "agenda/baseline",
        {"draft": SURVEY, "baseline": COVERAGE_JSON},
        *("agenda", SURVEY, "--baseline", COVERAGE_JSON),
        status=400,
    ),
    _review(84, "digest", {"draft": SURVEY}, "digest", SURVEY),
    _review(
        85,
        "digest/baseline",
        {"draft": SURVEY, "baseline": DIGEST},
        *("digest", SURVEY, "--baseline", DIGEST),
        setup="digested",
    ),
    _post(81, "/api/review/agenda", {"draft": SURVEY}, "review", "agenda", SURVEY, slow=True),
)

GLOSSARY = "content/rendered/twin-basics/glossary.tex"
IDX = "content/rendered/twin-basics/book.idx"
OVERVIEW_MD = "content/rendered/overview.md"
NO_FIGURE = "content/drafts/dt-overview/figures/none.tex"


def _look(request, *argv, **extra):
    path = "/api/figure/look/draft" if "draft" in request else "/api/figure/look"
    return _post(95 if "draft" in request else 94, path, request, "figure", "look", *argv, **extra)


PROJECT_CASES = (
    _post(
        30,
        "/api/draft/dossier/export",
        {"names": ["dt-overview"]},
        "draft",
        "dossier",
        "export",
        "dt-overview",
    ),
    _post(
        30,
        "/api/draft/dossier/export",
        {"names": ["dt-overview/survey"], "with_rendered": True},
        *("draft", "dossier", "export", "dt-overview/survey", "--with-rendered"),
    ),
    _post(
        30,
        "/api/draft/dossier/export",
        {"names": ["nowhere"]},
        "draft",
        "dossier",
        "export",
        "nowhere",
        status=422,
    ),
    _post(
        30,
        "/api/draft/dossier/export",
        {"names": ["dt-overview/survey"], "at": "first"},
        *("draft", "dossier", "export", "dt-overview/survey", "--at", "first"),
        setup="snapshotted",
    ),
    _post(
        30,
        "/api/draft/dossier/export",
        {"names": ["dt-overview"], "at": "first"},
        *("draft", "dossier", "export", "dt-overview", "--at", "first"),
        status=400,
    ),
    _post(51, "/api/draft/registry/build", {"book": BOOK}, "draft", "registry", "build", BOOK),
    _post(
        52,
        "/api/draft/registry/build/back-matter",
        {"book": BOOK, "glossary": GLOSSARY},
        *("draft", "registry", "build", BOOK, "--glossary", GLOSSARY),
    ),
    _post(
        53,
        "/api/draft/registry/index",
        {"book": BOOK, "idx": IDX},
        *("draft", "registry", "index", BOOK, "--idx", IDX),
        status=409,
    ),
    _post(
        7,
        "/api/corpus/discover/out",
        {"phrase": ["digital", "twin"], "out": OVERVIEW_MD},
        *("corpus", "discover", "digital", "twin", "--out", OVERVIEW_MD),
    ),
    _look({"figure": NO_FIGURE}, NO_FIGURE, status=404),
    _look({"figure": CURRENT}, CURRENT, slow=True),
    _look({"figure": STALE, "draft": SURVEY}, STALE, "--draft", SURVEY, slow=True),
    _look(
        {"figure": CURRENT, "draft": SURVEY},
        *(CURRENT, "--draft", SURVEY),
        setup="corpus_changed",
        slow=True,
    ),
)

CASES = RENDER_CASES + DRAFT_CASES + REVIEW_CASES + PROJECT_CASES
