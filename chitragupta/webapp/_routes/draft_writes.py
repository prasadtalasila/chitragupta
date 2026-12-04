"""The drafting layer's tier-2 routes: outputs rebuilt from a draft or a
book the person owns. Each lands where the CLI writes it, so no route
takes `output_dir`."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from pydantic import StringConstraints

from chitragupta.core import config
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.draft_diff._command import build_diff
from chitragupta.core.draft.render import build_render
from chitragupta.core.evidence_appendix import build_evidence
from chitragupta.webapp._paths import confined
from chitragupta.webapp._routes._reads import Text, given
from chitragupta.webapp._routes._writes import Body, DraftBody, WriteRoute

# Pandoc infers the writer, so this is no allowlist; it becomes the output's
# suffix, so it holds no separator, and the CLI refuses a comma.
Format = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,16}$")]


def _path(value: str | None, field: str) -> str | None:
    return None if value is None else confined(value, field)


class Render(Body):
    input_path: Text
    output_format: Format | None = None
    documentclass: Text | None = None
    fontsize: Text | None = None
    papersize: Text | None = None
    margin: Text | None = None
    csl: Text | None = None
    collapse_citations: bool | None = None
    fragment: bool = False
    index_terms: Text | None = None


def _render(body: Render) -> dict:
    return {
        "input_path": confined(body.input_path, "input_path"),
        "fragment": body.fragment,
        **given(
            output_format=body.output_format,
            documentclass=body.documentclass,
            fontsize=body.fontsize,
            papersize=body.papersize,
            margin=body.margin,
            csl=_path(body.csl, "csl"),
            collapse_citations=body.collapse_citations,
            index_terms=_path(body.index_terms, "index_terms"),
        ),
    }


class Evidence(DraftBody):
    output_format: Format | None = None


class Diff(DraftBody):
    against: Text | None = None


def _draft(body: DraftBody) -> str:
    return confined(body.draft, "draft")


# The core reads `against` as a file when one is there, so a file is
# confined like any other path; anything else is a snapshot's number or label.
def _against(value: str | None) -> str | None:
    if value is None or not (Path(value).is_file() or (config.PROJECT_ROOT / value).is_file()):
        return value
    return confined(value, "against")


def _diff(output_format: str) -> Callable[[Diff], dict]:
    def arguments(body: Diff) -> dict:
        return {
            "draft": _draft(body),
            "against": _against(body.against),
            "output_format": output_format,
        }

    return arguments


ROUTES = (
    WriteRoute(
        "/api/draft/dossier/sections/write",
        20,
        DraftBody,
        build_dossier_sections,
        lambda b: {"draft": _draft(b), "citekeys": True, "write": True},
    ),
    WriteRoute(
        "/api/draft/evidence",
        38,
        Evidence,
        build_evidence,
        lambda b: {"draft": _draft(b), **given(output_format=b.output_format)},
    ),
    WriteRoute("/api/draft/render", 39, Render, build_render, _render),
    WriteRoute("/api/draft/diff", 59, Diff, build_diff, _diff("md")),
    WriteRoute("/api/draft/diff/redline", 60, Diff, build_diff, _diff("pdf")),
)
