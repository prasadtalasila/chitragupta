from _parity_cases import Case
from _parity_project import (
    BOOK,
    BOOK_TEX,
    BOOK_UNIT,
    BROKEN,
    CHAPTER,
    CURRENT,
    DIGESTED,
    FACTORY,
    OUTLINED,
    OVERVIEW,
    PAPER,
    STALE,
    SURVEY,
    SYNC,
    TRUST,
    TUTORIAL,
    UNSIGNED,
)

LEDGER = "/api/corpus/ledger"
SEARCH = "/api/draft/retrieve/search"
DOSSIER_LIST = "/api/draft/dossier/list"
STATUS = "/api/draft/dossier/status"
OUTLINE = "/api/draft/dossier/outline"
GATE = "/api/draft/gate"
TLDR = "/api/draft/tldr/show"
FIGURES = "/api/draft/figures"
SYNTHESIS = "/api/review/synthesis"
SPEC_STATUS = "/api/draft/spec/status"
SPEC_SHOW = "/api/draft/spec/show"
UNIT_STATUS = "/api/draft/unit/status"
BOOK_STATUS = "/api/draft/book/status"
VERSIONS = "/api/draft/dossier/versions"
BACKUPS = "/api/draft/dossier/backups"
UPKEEP = "/api/draft/dossier/upkeep"
SECTIONS = "/api/draft/dossier/sections"
BRIEF = "/api/draft/dossier/brief"
ACRONYMS = "/api/draft/dossier/acronyms-suggest"
CHECK_EVIDENCE = "/api/draft/dossier/check-evidence"
DOSSIER_DISCOVER = "/api/draft/dossier/discover"
EVIDENCE = "/api/draft/retrieve/evidence"
STYLE = "/api/draft/style"
ALIGN = "/api/draft/spec/align"
CONTRACT = "/api/draft/unit/contract"
REGISTRY_CHECK = "/api/draft/registry/check"
EXCERPT = "/api/draft/registry/excerpt"

MISSING = "content/drafts/dt-overview/missing.md"
NO_BOOK = "content/drafts/no-book"
SECTION = "2. Keeping the twin true"

STEPS_DRAFTS = (SURVEY, TUTORIAL, CHAPTER, TRUST, OUTLINED, PAPER)
SORTS = ("citekey", "title", "authors", "year", "status")
DESCENDING = ("match", "title", "authors", "year", "status")


def _get(row, path, request, *argv):
    return Case(row=row, method="GET", path=path, request=request, argv=argv)


def _ledger(request, *flags):
    return _get(4, LEDGER, request, "corpus", "ledger", *flags)


LEDGER_CASES = (
    _ledger({}),
    _ledger({"list": "true"}, "--list"),
    _ledger({"status": "parsed"}, "--status", "parsed"),
    _ledger({"status": "parse_failed"}, "--status", "parse_failed"),
    _ledger({"status": "parsed", "list": "true"}, "--list", "--status", "parsed"),
    _ledger({"collection": "twins"}, "--collection", "twins"),
    _ledger({"collections": "true"}, "--collections"),
    _ledger({"citekey": OVERVIEW}, "--citekey", OVERVIEW),
    _ledger({"find": "twin"}, "--find", "twin"),
    _ledger({"find": "sample_dt", "in": "citekey"}, "--find", "sample_dt", "--in", "citekey"),
    _ledger({"find": "gupta", "in": "author"}, "--find", "gupta", "--in", "author"),
    _ledger({"find": "standards", "in": "title"}, "--find", "standards", "--in", "title"),
    _ledger({"find": "twin", "status": "parsed"}, "--find", "twin", "--status", "parsed"),
    _ledger({"author": "C. Chen"}, "--author", "C. Chen"),
    *(_ledger({"sort": sort}, "--sort", sort) for sort in SORTS),
    *(_ledger({"sort": sort, "desc": "true"}, "--sort", sort, "--desc") for sort in DESCENDING),
    _ledger({"find": "sample", "grouped": "true"}, "--find", "sample", "--grouped"),
    _ledger(
        {"find": "d", "grouped": "true", "limit": "2"}, "--find", "d", "--grouped", "--limit", "2"
    ),
)


def _search(request, *argv):
    return _get(33, SEARCH, request, "draft", "retrieve", "search", *argv)


SEARCH_DT = _search({"q": "DT"}, "DT")

SEARCH_CASES = (
    _search({"q": "synchronisation"}, "synchronisation"),
    SEARCH_DT,
    _search({"q": "digtial"}, "digtial"),
    _search({"q": "the of x"}, "the of x"),
    _search(
        {"q": "digital twin", "k": "2", "chars": "40"}, "digital twin", "--k", "2", "--chars", "40"
    ),
    _search({"q": "digital", "collection": "twins"}, "digital", "--collection", "twins"),
    _search({"q": "digital twin", "unit": "passage"}, "digital twin", "--unit", "passage"),
)


def _draft(row, path, request, *argv):
    return _get(row, path, request, "draft", *argv)


DRAFT_CASES = (
    _draft(29, DOSSIER_LIST, {}, "dossier", "list"),
    _draft(13, STATUS, {"all": "true"}, "dossier", "status", "--all"),
    _draft(13, STATUS, {"draft": SURVEY}, "dossier", "status", SURVEY),
    *(
        _draft(13, STATUS, {"draft": d, "steps": "true"}, "dossier", "status", d, "--steps")
        for d in STEPS_DRAFTS
    ),
    _draft(
        23, OUTLINE, {"draft": OUTLINED, "check": "true"}, "dossier", "outline", OUTLINED, "--check"
    ),
    _draft(23, OUTLINE, {"draft": OUTLINED}, "dossier", "outline", OUTLINED),
    *(
        _draft(153, "/api/draft/dossier/points", {"draft": d}, "dossier", "points", d)
        for d in (CHAPTER, OUTLINED)
    ),
    _draft(
        23, OUTLINE, {"draft": SURVEY, "check": "true"}, "dossier", "outline", SURVEY, "--check"
    ),
    *(_draft(10, GATE, {"draft": d}, "gate", d) for d in (SURVEY, TRUST, OUTLINED)),
    _draft(10, GATE, {"book": BOOK}, "gate", BOOK_TEX),
    _draft(10, GATE, {"book": UNSIGNED}, "gate", "content/rendered/unsigned/book.tex"),
    *(_draft(57, TLDR, {"citekey": key}, "tldr", "show", key) for key in (OVERVIEW, FACTORY)),
    _draft(58, FIGURES, {"citekey": OVERVIEW}, "figures", OVERVIEW),
)

BOOK_CASES = (
    *(
        _draft(44, SPEC_STATUS, {"book": b, "pipeline": "true"}, "spec", "status", b, "--pipeline")
        for b in (BOOK, UNSIGNED, BROKEN)
    ),
    _draft(44, SPEC_STATUS, {"book": BOOK}, "spec", "status", BOOK),
    _draft(44, SPEC_STATUS, {"book": UNSIGNED}, "spec", "status", UNSIGNED),
    _draft(44, SPEC_STATUS, {"all": "true"}, "spec", "status", "--all"),
    _draft(42, SPEC_SHOW, {"book": BOOK}, "spec", "show", BOOK),
    _draft(
        42,
        SPEC_SHOW,
        {"book": BOOK, "unit": "ch-staleness"},
        "spec",
        "show",
        BOOK,
        "--unit",
        "ch-staleness",
    ),
    _draft(
        42, SPEC_SHOW, {"book": BOOK, "unit": "no-such"}, "spec", "show", BOOK, "--unit", "no-such"
    ),
    _draft(50, UNIT_STATUS, {"book": BOOK}, "unit", "status", BOOK),
    _draft(50, UNIT_STATUS, {"book": UNSIGNED}, "unit", "status", UNSIGNED),
    _draft(133, BOOK_STATUS, {"book": BOOK}, "book", "status", BOOK),
)

REVIEW_CASES = (
    _get(108, "/api/review/activity", {}, "review", "activity"),
    _get(108, "/api/review/activity", {"stale": "true"}, "review", "activity", "--stale"),
    _get(
        108,
        "/api/review/activity",
        {"since": "2026-01-01", "draft": "overview", "limit": "1"},
        "review",
        "activity",
        "--since",
        "2026-01-01",
        "--draft",
        "overview",
        "--limit",
        "1",
    ),
    _get(69, SYNTHESIS, {"draft": SURVEY}, "review", "synthesis", SURVEY),
    _get(
        69,
        SYNTHESIS,
        {"draft": SURVEY, "unit": "section"},
        "review",
        "synthesis",
        SURVEY,
        "--unit",
        "section",
    ),
    _get(124, "/api/review/sources", {"draft": SURVEY}, "review", "sources", SURVEY),
    _get(124, "/api/review/sources", {"draft": MISSING}, "review", "sources", MISSING),
    *(
        _get(162, "/api/review/results", {"draft": d}, "review", "results", d)
        for d in (SURVEY, TRUST, BOOK_TEX, MISSING)
    ),
    *(
        _get(
            162,
            "/api/review/results",
            {"draft": SURVEY, "aid": aid},
            "review",
            "results",
            SURVEY,
            "--aid",
            aid,
        )
        for aid in ("provenance", "verbatim", "synthesis", "union")
    ),
    _get(125, "/api/review/candidates", {"draft": SURVEY}, "review", "candidates", SURVEY),
    _get(125, "/api/review/candidates", {"draft": MISSING}, "review", "candidates", MISSING),
    *(
        _get(128, "/api/review/uncited-cards", {"draft": d}, "review", "uncited-cards", d)
        for d in (SURVEY, MISSING)
    ),
    _get(
        128,
        "/api/review/uncited-cards",
        {"draft": SURVEY, "genre": "tutorial"},
        *("review", "uncited-cards", SURVEY, "--genre", "tutorial"),
    ),
    *(
        _get(135, "/api/review/verbatim-cards", {"draft": d}, "review", "verbatim-cards", d)
        for d in (SURVEY, DIGESTED)
    ),
)

DOSSIER_CASES = (
    *(_draft(17, VERSIONS, {"draft": d}, "dossier", "versions", d) for d in (SURVEY, MISSING)),
    *(_draft(161, BACKUPS, {"draft": d}, "dossier", "backups", d) for d in (SURVEY, MISSING)),
    _draft(161, BACKUPS, {}, "dossier", "backups"),
    *(_draft(164, UPKEEP, {"draft": d}, "dossier", "upkeep", d) for d in (SURVEY, TRUST, MISSING)),
    *(
        _draft(
            164, UPKEEP, {"draft": SURVEY, "job": job}, "dossier", "upkeep", SURVEY, "--job", job
        )
        for job in ("corpus", "renames", "unused", "wording", "acronyms")
    ),
    _draft(19, SECTIONS, {"draft": SURVEY}, "dossier", "sections", SURVEY),
    _draft(
        19,
        SECTIONS,
        {"draft": SURVEY, "citekeys": "true"},
        "dossier",
        "sections",
        SURVEY,
        "--citekeys",
    ),
    _draft(19, SECTIONS, {"draft": MISSING}, "dossier", "sections", MISSING),
    _draft(24, BRIEF, {"draft": SURVEY, "citekeys": [SYNC]}, "dossier", "brief", SURVEY, SYNC),
    _draft(
        24,
        BRIEF,
        {"draft": SURVEY, "citekeys": [SYNC, OVERVIEW], "check": "true"},
        "dossier",
        "brief",
        SURVEY,
        SYNC,
        OVERVIEW,
        "--check",
    ),
    _draft(
        24,
        BRIEF,
        {"draft": SURVEY, "section": SECTION},
        "dossier",
        "brief",
        SURVEY,
        "--section",
        SECTION,
    ),
    _draft(24, BRIEF, {"draft": SURVEY}, "dossier", "brief", SURVEY),
    *(
        _draft(26, ACRONYMS, {"draft": d}, "dossier", "acronyms-suggest", d)
        for d in (SURVEY, MISSING)
    ),
    _draft(28, CHECK_EVIDENCE, {"draft": SURVEY}, "dossier", "check-evidence", SURVEY),
    _draft(
        28,
        CHECK_EVIDENCE,
        {"draft": SURVEY, "score": "true"},
        "dossier",
        "check-evidence",
        SURVEY,
        "--score",
    ),
    _draft(28, CHECK_EVIDENCE, {"draft": MISSING}, "dossier", "check-evidence", MISSING),
    _draft(107, DOSSIER_DISCOVER, {"paper": SYNC}, "dossier", "discover", "--paper", SYNC),
    _draft(107, DOSSIER_DISCOVER, {"contested": "true"}, "dossier", "discover", "--contested"),
    _draft(
        107,
        DOSSIER_DISCOVER,
        {"query": "synchronisation"},
        "dossier",
        "discover",
        "synchronisation",
    ),
    _draft(
        107,
        DOSSIER_DISCOVER,
        {"topic": "digital twin"},
        "dossier",
        "discover",
        "--topic",
        "digital twin",
    ),
    _draft(107, DOSSIER_DISCOVER, {"topics": "true"}, "dossier", "discover", "--topics"),
    _draft(107, DOSSIER_DISCOVER, {}, "dossier", "discover"),
    _draft(
        107,
        DOSSIER_DISCOVER,
        {"verdict": "rejected", "draft": "survey"},
        "dossier",
        "discover",
        "--verdict",
        "rejected",
        "--draft",
        "survey",
    ),
    _draft(
        107, DOSSIER_DISCOVER, {"group_by": "draft"}, "dossier", "discover", "--group-by", "draft"
    ),
    _draft(
        107,
        DOSSIER_DISCOVER,
        {"paper": SYNC, "group_by": "topic"},
        "dossier",
        "discover",
        "--paper",
        SYNC,
        "--group-by",
        "topic",
    ),
)


def _evidence(request, *argv):
    return _draft(35, EVIDENCE, request, "retrieve", "evidence", *argv)


DRAFTING_CASES = (
    _evidence({"query": "synchronisation", "citekey": SYNC}, "synchronisation", "--citekey", SYNC),
    _evidence(
        {"query": "staleness", "citekey": SYNC, "chars": "120", "windows": "3"},
        "staleness",
        "--citekey",
        SYNC,
        "--chars",
        "120",
        "--windows",
        "3",
    ),
    _evidence({"query": "twin", "citekey": "no_such_key"}, "twin", "--citekey", "no_such_key"),
    _draft(40, STYLE, {"drafts": [SURVEY, TUTORIAL]}, "style", SURVEY, TUTORIAL),
    _draft(
        40, STYLE, {"drafts": [TRUST], "language": "en-US"}, "style", TRUST, "--language", "en-US"
    ),
    _draft(40, STYLE, {"drafts": [MISSING]}, "style", MISSING),
    _draft(178, f"{STYLE}/suggest", {"word": "recieve"}, "style", "suggest", "recieve"),
    _draft(
        178,
        f"{STYLE}/suggest",
        {"word": "contoller", "draft": SURVEY},
        *("style", "suggest", "contoller", "--draft", SURVEY),
    ),
    _draft(179, f"{STYLE}/words", {}, "style", "words"),
    *(_draft(45, ALIGN, {"book": b}, "spec", "align", b) for b in (BOOK, UNSIGNED, NO_BOOK)),
    _draft(
        48,
        CONTRACT,
        {"book": BOOK, "unit": "ch-staleness"},
        "unit",
        "contract",
        BOOK,
        "ch-staleness",
    ),
    _draft(
        48,
        CONTRACT,
        {"book": BOOK, "unit": "ch-staleness", "sources": [SYNC, OVERVIEW]},
        "unit",
        "contract",
        BOOK,
        "ch-staleness",
        "--source",
        SYNC,
        "--source",
        OVERVIEW,
    ),
    _draft(48, CONTRACT, {"book": BOOK, "unit": "no-such"}, "unit", "contract", BOOK, "no-such"),
    *(_draft(54, REGISTRY_CHECK, {"book": b}, "registry", "check", b) for b in (BOOK, NO_BOOK)),
    _draft(
        55,
        EXCERPT,
        {"book": BOOK, "unit": "ch-staleness"},
        "registry",
        "excerpt",
        BOOK,
        "ch-staleness",
    ),
    _draft(55, EXCERPT, {"book": NO_BOOK, "unit": "x"}, "registry", "excerpt", NO_BOOK, "x"),
)

VERBATIM = "/api/review/verbatim"
TOPICS = "/api/corpus/topics"
DOCTOR = "/api/doctor"
FIGURE_SYNC = "/api/figure/sync/check"
FIGURE_CHECK = "/api/figure/check"
COVERAGE = "/api/review/coverage"
UNFILED = ("provenance", "agenda", "digest")
AIDS = ("figure", "uncited", "quotation", "support", "union")
BASELINE = "content/review/dt-overview/survey.verbatim.json"


def _review(row, path, request, *argv, scope="unrestricted"):
    return Case(
        row=row, method="GET", path=path, request=request, argv=("review", *argv), scope=scope
    )


VERBATIM_CASES = (
    _review(
        62,
        f"{VERBATIM}/overlap",
        {"draft": SURVEY, "citekey": SYNC},
        "verbatim",
        "overlap",
        SURVEY,
        SYNC,
    ),
    _review(
        62,
        f"{VERBATIM}/overlap",
        {"draft": SURVEY, "citekey": SYNC, "n": "3"},
        "verbatim",
        "overlap",
        SURVEY,
        SYNC,
        "--n",
        "3",
    ),
    _review(
        62,
        f"{VERBATIM}/overlap",
        {"draft": MISSING, "citekey": SYNC},
        "verbatim",
        "overlap",
        MISSING,
        SYNC,
    ),
    _review(63, f"{VERBATIM}/scan", {"draft": SURVEY}, "verbatim", "scan", SURVEY),
    _review(
        63,
        f"{VERBATIM}/scan",
        {"draft": TUTORIAL, "min_run": "4", "gap": "0", "limit": "2"},
        "verbatim",
        "scan",
        TUTORIAL,
        "--min-run",
        "4",
        "--gap",
        "0",
        "--limit",
        "2",
    ),
    _review(63, f"{VERBATIM}/scan", {"draft": MISSING}, "verbatim", "scan", MISSING),
    _review(
        65,
        f"{VERBATIM}/recheck",
        {"draft": SURVEY, "baseline": BASELINE},
        "verbatim",
        "recheck",
        SURVEY,
        "--baseline",
        BASELINE,
    ),
    _review(
        65,
        f"{VERBATIM}/recheck",
        {"draft": SURVEY, "baseline": SURVEY},
        "verbatim",
        "recheck",
        SURVEY,
        "--baseline",
        SURVEY,
    ),
    _review(
        66,
        f"{VERBATIM}/locate",
        {"citekey": SYNC, "phrases": ["digital twin", "state"]},
        "verbatim",
        "locate",
        SYNC,
        "digital twin",
        "state",
    ),
    _review(
        66,
        f"{VERBATIM}/locate",
        {"citekey": "no_such_key", "phrases": ["x"]},
        "verbatim",
        "locate",
        "no_such_key",
        "x",
    ),
)

AID_CASES = (
    _review(
        67,
        COVERAGE,
        {"draft": SURVEY, "queries": ["digital twin"]},
        "coverage",
        SURVEY,
        "--query",
        "digital twin",
    ),
    _review(
        67,
        COVERAGE,
        {"draft": CHAPTER, "queries": ["staleness", "synchronisation"], "k": "2"},
        "coverage",
        CHAPTER,
        "--query",
        "staleness",
        "--query",
        "synchronisation",
        "--k",
        "2",
    ),
    _review(
        67, COVERAGE, {"draft": MISSING, "queries": ["x"]}, "coverage", MISSING, "--query", "x"
    ),
    *(
        _review(row, f"/api/review/{aid}", {"draft": d}, aid, d)
        for row, aid in zip((71, 73, 75, 77, 79), AIDS, strict=True)
        for d in (SURVEY, TRUST)
    ),
    _review(
        73,
        "/api/review/uncited",
        {"draft": SURVEY, "genre": "tutorial"},
        "uncited",
        SURVEY,
        "--genre",
        "tutorial",
    ),
    _review(79, "/api/review/union", {"draft": BOOK_UNIT}, "union", BOOK_UNIT),
    *(
        _review(121, "/api/review/authorship", {"draft": d}, "authorship", d)
        for d in (SURVEY, TRUST, MISSING)
    ),
    *(
        _review(row, f"/api/review/{aid}", {"draft": d}, aid, d, scope="read")
        for row, aid in zip((61, 81, 84), UNFILED, strict=True)
        for d in (SURVEY, MISSING)
    ),
)

PROJECT_CASES = (
    _get(5, TOPICS, {}, "corpus", "topics"),
    _get(5, TOPICS, {"topic": "digital twin"}, "corpus", "topics", "--topic", "digital twin"),
    _get(5, TOPICS, {"topic": "no such topic"}, "corpus", "topics", "--topic", "no such topic"),
    _get(89, DOCTOR, {}, "doctor"),
    *(
        _get(163, "/api/figure/list", {"draft": d}, "figure", "list", d)
        for d in (SURVEY, TRUST, MISSING)
    ),
    _get(92, FIGURE_SYNC, {}, "figure", "sync", "--check"),
    *(
        _get(92, FIGURE_SYNC, {"paths": [f]}, "figure", "sync", f, "--check")
        for f in (CURRENT, STALE)
    ),
    _get(92, FIGURE_SYNC, {"paths": [CURRENT, STALE]}, "figure", "sync", CURRENT, STALE, "--check"),
    _get(96, FIGURE_CHECK, {"figure": CURRENT}, "figure", "check", CURRENT),
    _get(
        96,
        FIGURE_CHECK,
        {"figure": CURRENT, "page": "book", "width": "300", "layout": "pipeline"},
        "figure",
        "check",
        CURRENT,
        "--page",
        "book",
        "--width",
        "300",
        "--layout",
        "pipeline",
    ),
    _get(
        96,
        FIGURE_CHECK,
        {"figure": "content/drafts/dt-overview/figures/none.tex"},
        "figure",
        "check",
        "content/drafts/dt-overview/figures/none.tex",
    ),
)


PAPER_CASES = (
    Case(
        row=104,
        method="GET",
        path="/api/paper",
        request={"citekey": OVERVIEW},
        argv=("draft", "paper", OVERVIEW),
        differs="envelope",
        shape="api/paper",
    ),
    Case(
        row=104,
        method="GET",
        path="/api/paper",
        request={"citekey": ".."},
        argv=("draft", "paper", ".."),
        status=400,
    ),
)

PLACE = "/api/draft/paper"


def _place(request, *argv, **extra):
    return Case(
        row=104,
        method="GET",
        path=PLACE,
        request={"citekey": OVERVIEW, **request},
        argv=("draft", "paper", OVERVIEW, *argv),
        **extra,
    )


PLACE_CASES = (
    _place({}),
    _place({"page": "1", "at": ["60,650", "70,640"]}, *"--page 1 --at 60,650 --at 70,640".split()),
    _place({"page": "1", "at": "1,1", "words": "twin"}, *"--page 1 --at 1,1 --words twin".split()),
    _place({"at": "1,1"}, "--at", "1,1", status=400),
)

PDF_INFO = "/api/corpus/pdf"

PDF_CASES = (
    _get(165, PDF_INFO, {"citekey": OVERVIEW}, "corpus", "pdf", OVERVIEW),
    Case(
        row=165,
        method="GET",
        path=PDF_INFO,
        request={"citekey": ".."},
        argv=("corpus", "pdf", ".."),
        status=400,
    ),
)

PICK_TARGETS = "/api/draft/dossier/pick-targets"

PICK_CASES = (
    Case(
        row=105,
        method="GET",
        path=PICK_TARGETS,
        request={"draft": OUTLINED},
        argv=("draft", "dossier", "pick", OUTLINED),
        differs="pick",
        shape="api/pick-targets",
    ),
    Case(
        row=105,
        method="GET",
        path=PICK_TARGETS,
        request={},
        argv=("draft", "dossier", "pick"),
        differs="pick",
        shape="api/pick-targets",
    ),
)

STYLE_CASES = (
    Case(
        row=99,
        method="GET",
        path="/api/draft/dossier/style",
        request={"draft": OUTLINED},
        argv=("draft", "dossier", "style", OUTLINED, "--check"),
    ),
    Case(
        row=99,
        method="GET",
        path="/api/draft/dossier/style",
        request={"draft": PAPER},
        argv=("draft", "dossier", "style", PAPER, "--check"),
        status=404,
    ),
    Case(
        row=102,
        method="GET",
        path="/api/draft/style-notes/show",
        request={"citekey": SYNC},
        argv=("draft", "style-notes", "show", SYNC),
    ),
    Case(
        row=110,
        method="GET",
        path="/api/draft/tokens/show",
        request={"by": "session"},
        argv=("draft", "tokens", "show", "--by", "session"),
    ),
)

DISCOVER = "/api/corpus/discover"
TWIN = "digital twin"
ANOMALY = "anomaly detection"
STANDARDS = "interoperability standards"


def _discover(request, *argv, status=200):
    return Case(
        row=6,
        method="GET",
        path=DISCOVER,
        request=request,
        argv=("corpus", "discover", *argv),
        status=status,
    )


TOPIC_CASES = (
    _discover({}),
    _discover({"phrase": TWIN}, TWIN),
    _discover({"paper": FACTORY}, "--paper", FACTORY),
    _discover({"why": [TWIN, ANOMALY]}, "--why", TWIN, ANOMALY),
    _discover({"groups": "2"}, "--groups", "2"),
    _discover({"phrase": TWIN, "hops": "2"}, TWIN, "--hops", "2"),
    _discover(
        {"phrase": TWIN, "hops": "all", "family": "semantic"},
        *(TWIN, "--hops", "all", "--family", "semantic"),
    ),
    _discover({"clusters": "true"}, "--clusters"),
    _discover({"clusters": "true", "inflation": "1.5"}, "--clusters", "--inflation", "1.5"),
    _discover(
        {"path": [TWIN, STANDARDS], "family": "semantic"},
        "--path",
        TWIN,
        STANDARDS,
        "--family",
        "semantic",
    ),
    _discover(
        {"path": [TWIN, ANOMALY], "family": "overlap"},
        "--path",
        TWIN,
        ANOMALY,
        "--family",
        "overlap",
    ),
    _discover({"compare": [TWIN, ANOMALY, STANDARDS]}, "--compare", TWIN, ANOMALY, STANDARDS),
    _discover({"origins": "seed"}, "--origins", "seed"),
    _discover({"groups": "2", "origins": "emergent"}, "--groups", "2", "--origins", "emergent"),
    _discover({"origins": "nowhere"}, "--origins", "nowhere", status=400),
    _discover(
        {"path": [TWIN, ANOMALY], "family": "overlap", "origins": "seed"},
        "--path",
        TWIN,
        ANOMALY,
        "--family",
        "overlap",
        "--origins",
        "seed",
        status=400,
    ),
    _discover({"min_papers": "2"}, "--min-papers", "2"),
    _discover(
        {"path": [TWIN, ANOMALY], "family": "overlap", "min_papers": "2"},
        *("--path", TWIN, ANOMALY, "--family", "overlap", "--min-papers", "2"),
        status=400,
    ),
    _discover({"around": TWIN}, "--around", TWIN),
    _discover(
        {"around": [TWIN, ANOMALY], "steps": "all", "family": "semantic", "limit": "3"},
        *("--around", TWIN, ANOMALY, "--steps", "all", "--family", "semantic", "--limit", "3"),
    ),
    _discover({"around": TWIN, "steps": "0"}, "--around", TWIN, "--steps", "0", status=400),
    _discover({"phrase": TWIN, "hops": "none"}, TWIN, "--hops", "none", status=400),
)

CITATIONS = "/api/corpus/citations"
OUTSIDE_PAPER = "W1000000004"


def _citations(request, *argv, **extra):
    return Case(
        row=134,
        method="GET",
        path=CITATIONS,
        request=request,
        argv=("corpus", "citations", *argv),
        **extra,
    )


CITATION_CASES = (
    _citations({}),
    _citations({"filter": "cited_by_count:10.."}, "--filter", "cited_by_count:10.."),
    _citations(
        {"filter": ["work_type:review", "work_type:article"]},
        *("--filter", "work_type:review", "--filter", "work_type:article"),
    ),
    _citations({"find": "twin"}, "--find", "twin"),
    _citations({"missing": "true"}, "--missing"),
    _citations({"influential": "true"}, "--influential"),
    _citations({"fields": "true"}, "--fields"),
    _citations({"paper": OUTSIDE_PAPER}, "--paper", OUTSIDE_PAPER),
    _citations({"paper": SYNC}, "--paper", SYNC),
    _citations({"sort": "year", "desc": "true"}, "--sort", "year", "--desc"),
    _citations({"around": SYNC}, "--around", SYNC),
    _citations(
        {
            "around": [SYNC, OUTSIDE_PAPER],
            "direction": "cites",
            "min_cites": "2",
            "min_cited_by": "3",
            "limit": "4",
        },
        *("--around", SYNC, "--around", OUTSIDE_PAPER, "--direction", "cites"),
        *("--min-cites", "2", "--min-cited-by", "3", "--limit", "4"),
    ),
    _citations({"around": SYNC, "limit": "0"}, "--around", SYNC, "--limit", "0", status=400),
    _citations({"filter": "colour:red"}, "--filter", "colour:red", status=400),
    _citations({"paper": "W1999999999"}, "--paper", "W1999999999", status=404),
)

NETWORK_STATE_CASES = (
    _citations({}, setup="no_network"),
    _citations({}, setup="unusable_network", status=422),
    _citations({}, setup="older_bibliography"),
)

PREFERENCES = _get(149, "/api/draft/preferences/list", {}, "draft", "preferences", "list")

QUERY_RUN = "/api/draft/query/run"
QUERY_CASES = (
    _get(138, QUERY_RUN, {"q": "digital twin"}, "draft", "query", "run", "digital twin"),
    _get(138, QUERY_RUN, {"q": "a the"}, "draft", "query", "run", "a the"),
    _get(138, QUERY_RUN, {"q": "twin", "k": "1"}, "draft", "query", "run", "twin", "--k", "1"),
    _get(
        138,
        QUERY_RUN,
        {"q": "twin", "collection": "twins"},
        *("draft", "query", "run", "twin", "--collection", "twins"),
    ),
    _get(146, "/api/draft/actions/list", {}, "draft", "actions", "list"),
    _get(140, "/api/draft/query/list", {}, "draft", "query", "list"),
    _get(140, "/api/draft/query/list", {"find": "x"}, "draft", "query", "list", "--find", "x"),
)

CARD_LIST = "/api/profile/card/list"
CARD_SHOW = "/api/profile/card/show"
CARD_CHECK = "/api/profile/card/check"
READER = "/api/review/reader"


def _card(row, path, name, verb, status=200):
    return Case(
        row=row,
        method="GET",
        path=path,
        request={"name": name},
        argv=("profile", "card", verb, name),
        status=status,
    )


def _brief(request, *argv, status=200):
    return Case(
        row=175,
        method="GET",
        path=f"{READER}/brief",
        request=request,
        argv=("review", "reader", SURVEY, "--brief", *argv),
        status=status,
    )


CARD_CASES = (
    Case(row=170, method="GET", path=CARD_LIST, request={}, argv=("profile", "card", "list")),
    _card(171, CARD_SHOW, "ece-me-cs", "show"),
    _card(171, CARD_SHOW, "nope", "show", 404),
    _card(172, CARD_CHECK, "me", "check"),
    _card(172, CARD_CHECK, "nope", "check", 404),
)

READER_CASES = (
    Case(
        row=175,
        method="GET",
        path=READER,
        request={"draft": SURVEY},
        argv=("review", "reader", SURVEY),
        status=404,
    ),
    _brief({"draft": SURVEY, "card": "ece"}, "--card", "ece"),
    _brief({"draft": SURVEY, "card": "draft-reader"}, "--card", "draft-reader"),
    _brief({"draft": SURVEY, "card": "nope"}, "--card", "nope", status=404),
)

CASES = (
    *LEDGER_CASES,
    *SEARCH_CASES,
    *QUERY_CASES,
    *DRAFT_CASES,
    *BOOK_CASES,
    *REVIEW_CASES,
    *DOSSIER_CASES,
    *DRAFTING_CASES,
    *VERBATIM_CASES,
    *AID_CASES,
    *PROJECT_CASES,
    *PAPER_CASES,
    *PLACE_CASES,
    *PDF_CASES,
    *PICK_CASES,
    *STYLE_CASES,
    *TOPIC_CASES,
    *CITATION_CASES,
    *CARD_CASES,
    *READER_CASES,
    PREFERENCES,
)
