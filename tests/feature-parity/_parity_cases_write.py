from _parity_cases import Case
from _parity_project import SURVEY, TRUST

RENDER = "/api/draft/render"

MISSING = "content/drafts/dt-overview/missing.md"
LOOSE = "notes.md"


def _post(row, path, request, *argv, **extra):
    return Case(row=row, method="POST", path=path, request=request, argv=argv, **extra)


def _render(request, *argv, **extra):
    return _post(39, RENDER, request, "draft", "render", *argv, **extra)


RENDER_CASES = (
    *(
        _render({"input_path": SURVEY, "output_format": f}, SURVEY, "--format", f)
        for f in ("md", "tex", "docx")
    ),
    _render({"input_path": TRUST, "output_format": "md"}, TRUST, "--format", "md"),
    _render(
        {"input_path": SURVEY, "output_format": "tex", "fragment": True},
        SURVEY,
        "--format",
        "tex",
        "--fragment",
    ),
    _render({"input_path": SURVEY}, SURVEY, slow=True),
    _render({"input_path": MISSING, "output_format": "md"}, MISSING, "--format", "md"),
    _render({"input_path": LOOSE, "output_format": "md"}, LOOSE, "--format", "md", setup="loose"),
    _render(
        {"input_path": SURVEY, "output_format": "md"},
        SURVEY,
        "--format",
        "md",
        setup="no_ledger",
    ),
    _render(
        {"input_path": SURVEY, "output_format": "md"},
        SURVEY,
        "--format",
        "md",
        setup="corpus_changed",
    ),
    _render(
        {"input_path": SURVEY, "output_format": "tex"},
        SURVEY,
        "--format",
        "tex",
        setup="no_tools",
    ),
)

CASES = RENDER_CASES
