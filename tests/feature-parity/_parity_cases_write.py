from _parity_cases import Case
from _parity_project import SURVEY, TRUST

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
    *(
        _render({"input_path": SURVEY, "output_format": f}, SURVEY, "--format", f)
        for f in ("md", "tex", "docx")
    ),
    _md(TRUST),
    _render(
        {"input_path": SURVEY, "output_format": "tex", "fragment": True},
        *(SURVEY, "--format", "tex", "--fragment"),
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
    _evidence(SURVEY, "--format", "tex"),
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

CASES = RENDER_CASES + DRAFT_CASES
