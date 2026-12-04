from _parity_cases import Case
from _parity_project import (
    BOOK,
    BOOK_TEX,
    BROKEN,
    CHAPTER,
    FACTORY,
    OUTLINED,
    OVERVIEW,
    PAPER,
    SURVEY,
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
)

REVIEW_CASES = (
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
)

CASES = (*LEDGER_CASES, *SEARCH_CASES, *DRAFT_CASES, *BOOK_CASES, *REVIEW_CASES)
