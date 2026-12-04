"""The drafting layer's tier-2 routes: outputs rebuilt from a draft or a
book the person owns. Each lands where the CLI writes it, so no route
takes `output_dir`."""

from typing import Annotated

from pydantic import StringConstraints

from chitragupta.core.draft.render import build_render
from chitragupta.webapp._paths import confined
from chitragupta.webapp._routes._reads import Text, given
from chitragupta.webapp._routes._writes import Body, WriteRoute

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


ROUTES = (WriteRoute("/api/draft/render", 39, Render, build_render, _render),)
