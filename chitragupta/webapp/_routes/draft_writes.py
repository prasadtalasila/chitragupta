"""The drafting layer's tier-2 routes: outputs rebuilt from a draft or a book the person owns. Each
lands where the CLI writes it, so no route takes `output_dir`.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from pydantic import StringConstraints, model_validator

from chitragupta.core import config
from chitragupta.core.draft.dossier.archive import build_dossier_export
from chitragupta.core.draft.dossier.archive.name import free_archive_name
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.draft_diff._command import build_diff
from chitragupta.core.draft.registry._commands import build_registry_build
from chitragupta.core.draft.registry._index_command import build_registry_index
from chitragupta.core.draft.render import build_render
from chitragupta.core.draft.render_output._csl import names_a_style
from chitragupta.core.draft.evidence_appendix import build_evidence
from chitragupta.core.refusals import NotFound
from chitragupta.webapp._paths import DOSSIERS, RENDERED, confined
from chitragupta.webapp._routes._reads import Many, Text, given
from chitragupta.webapp._routes._writes import Body, DraftBody, WriteRoute

# Not an allowlist, since pandoc infers the writer. It becomes the output's suffix, so it holds no
# separator, and the CLI refuses a comma.
Format = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,16}$")]


def _path(value: str | None, field: str) -> str | None:
    return None if value is None else confined(value, field)


# Before the core runs, so a form can say it beside the field.
def _must_exist(value: str | None, field: str, found: bool) -> None:
    if value is not None and not found:
        raise NotFound(f"`{field}` names no file: {value}.")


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
    omit_solutions: bool = False

    @model_validator(mode="after")
    def solutions_need_a_tex_fragment(self) -> "Render":
        if self.omit_solutions and not (self.fragment and self.output_format == "tex"):
            raise ValueError("omit_solutions needs fragment and output_format tex.")
        return self


def _render(body: Render) -> dict:
    # Every path is confined before any is looked for.
    input_path = confined(body.input_path, "input_path")
    csl, terms = _path(body.csl, "csl"), _path(body.index_terms, "index_terms")
    _must_exist(body.csl, "csl", csl is not None and names_a_style(csl))
    _must_exist(body.index_terms, "index_terms", terms is not None and Path(terms).is_file())
    return {
        "input_path": input_path,
        "fragment": body.fragment,
        **given(
            output_format=body.output_format,
            documentclass=body.documentclass,
            fontsize=body.fontsize,
            papersize=body.papersize,
            margin=body.margin,
            csl=csl,
            collapse_citations=body.collapse_citations,
            # Markdown has no index: the table is checked above, and not passed on.
            index_terms=None if body.output_format == "md" else terms,
            omit_solutions=body.omit_solutions or None,
        ),
    }


class Evidence(DraftBody):
    output_format: Format | None = None


class Diff(DraftBody):
    against: Text | None = None


def _draft(body: DraftBody) -> str:
    return confined(body.draft, "draft")


# The core reads `against` as a file when one is there, so a file is confined like any other path.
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


class Export(Body):
    names: Many = ()
    with_rendered: bool = False
    at: Text | None = None


# The core's default name lands in the working directory, so a server running elsewhere names the
# archive at the root itself.
def _export(body: Export) -> dict:
    for name in body.names:
        confined(str(config.DOSSIERS_DIR / name), "names", DOSSIERS)
    names, root, out = list(body.names), confined(".", "out"), None
    if root != ".":
        out = free_archive_name(names, body.at, Path(root)).as_posix()
    return {
        "names": names,
        "with_rendered": body.with_rendered,
        **given(at=body.at, out=out),
    }


class Book(Body):
    book: Text


class BackMatter(Book):
    glossary: Text | None = None
    notation: Text | None = None
    index: Text | None = None
    solutions: Text | None = None

    @model_validator(mode="after")
    def one_at_least(self) -> "BackMatter":
        if not (self.glossary or self.notation or self.index or self.solutions):
            raise ValueError("Name at least one of glossary, notation, index and solutions.")
        return self


class Index(Book):
    idx: Text


def _book(body: Book) -> str:
    return confined(body.book, "book")


def _rendered(value: str | None, field: str) -> str | None:
    return None if value is None else confined(value, field, RENDERED)


def _back_matter(body: BackMatter) -> dict:
    return {
        "book": _book(body),
        **given(
            glossary=_rendered(body.glossary, "glossary"),
            notation=_rendered(body.notation, "notation"),
            index=_rendered(body.index, "index"),
            solutions=_rendered(body.solutions, "solutions"),
        ),
    }


ROUTES = (
    WriteRoute(
        "/api/draft/dossier/export",
        30,
        Export,
        build_dossier_export,
        _export,
        label="Export",
        files=("archive",),
    ),
    WriteRoute(
        "/api/draft/dossier/sections/write",
        20,
        DraftBody,
        build_dossier_sections,
        lambda b: {"draft": _draft(b), "citekeys": True, "write": True},
        label="Write sections.md",
        beside=True,
    ),
    WriteRoute(
        "/api/draft/evidence",
        38,
        Evidence,
        build_evidence,
        lambda b: {"draft": _draft(b), **given(output_format=b.output_format)},
        label="Write the evidence sidecar",
        renamed={"draft": "input"},
        files=("path",),
    ),
    WriteRoute(
        "/api/draft/render",
        39,
        Render,
        build_render,
        _render,
        label="Render",
        renamed={"input_path": "input"},
        files=("output",),
    ),
    WriteRoute(
        "/api/draft/registry/build",
        51,
        Book,
        build_registry_build,
        lambda b: {"book": _book(b)},
        label="Build",
    ),
    WriteRoute(
        "/api/draft/registry/build/back-matter",
        52,
        BackMatter,
        build_registry_build,
        _back_matter,
        label="Build the back matter",
    ),
    WriteRoute(
        "/api/draft/registry/index",
        53,
        Index,
        build_registry_index,
        lambda b: {"book": _book(b), "idx": _rendered(b.idx, "idx")},
        label="Build the index",
    ),
    WriteRoute(
        "/api/draft/diff",
        59,
        Diff,
        build_diff,
        _diff("md"),
        label="Write the change report",
        files=("report_file",),
    ),
    WriteRoute(
        "/api/draft/diff/redline",
        60,
        Diff,
        build_diff,
        _diff("pdf"),
        label="Redline",
        files=(
            "redline",
            "report_file",
        ),
    ),
)
