"""A draft's rendered files and which of them are older than the draft, and its rendered Markdown.
Read only.
"""

from pathlib import Path
from typing import Annotated, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core import config
from chitragupta.core.draft import evidence_appendix
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath, recorded_genre
from chitragupta.core.draft.rendered_markdown import with_math
from chitragupta.core.failures import explained
from chitragupta.core.refusals import NotFound
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused
from chitragupta.core.mtime import iso_at

NOT_QUOTED = "Nothing is quoted yet from the papers this draft cites."
OUT_OF_DATE = (
    "Out of date: the draft, its kept evidence or its sections changed after this file was made."
)
FORMATS = ("pdf", "md", "tex", "docx")


class RenderedFile(TypedDict):
    format: str
    path: str | None
    size: int | None
    modified: str | None
    stale: bool


class EvidenceFiles(TypedDict):
    """`papers` and `quotes` count what a file made now would hold. `genre_emits` is whether the
    draft's genre has a skill that makes one. `problem` is why the draft or its dossier could not be
    read, and then the counts say nothing. `said` is that nothing is quoted yet, or that a file here
    is out of date."""

    files: list[RenderedFile]
    papers: int
    quotes: int
    genre_emits: bool
    problem: str | None
    said: str | None


class RenderedFiles(TypedDict):
    draft: str
    folder: str
    draft_modified: str
    files: list[RenderedFile]
    stale: bool
    evidence: EvidenceFiles


class RenderedMarkdown(TypedDict):
    path: str
    text: str


def rendered_folder(draft: Path) -> Path:
    return config.mirrored_dir(draft, config.DRAFTS_DIR, config.RENDERED_DIR) or config.RENDERED_DIR


def _draft(draft: str) -> Path:
    path = Path(confined(draft, "draft", DRAFTS))
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    return path


def _absent(fmt: str) -> RenderedFile:
    return RenderedFile(format=fmt, path=None, size=None, modified=None, stale=False)


# Nanoseconds, not the ISO second the page shows: a render in the same second
# as the save is not stale.
def _file(path: Path, fmt: str, draft_ns: int) -> RenderedFile:
    if not path.is_file():
        return _absent(fmt)
    stat = path.stat()
    return RenderedFile(
        format=fmt,
        path=draft_relpath(path),
        size=stat.st_size,
        modified=iso_at(path),
        stale=stat.st_mtime_ns < draft_ns,
    )


# Every other format is made from the Markdown, so one older than it is of an earlier text.
def _evidence_file(draft: Path, folder: Path, fmt: str, source_ns: int) -> RenderedFile:
    markdown, path = (evidence_appendix.sidecar_path(draft, folder, each) for each in ("md", fmt))
    if not (markdown.is_file() and path.is_file()):
        return _absent(fmt)
    if path.stat().st_mtime_ns < markdown.stat().st_mtime_ns:
        return _absent(fmt)
    return _file(path, fmt, source_ns)


# A file that cannot be read is the card's own problem: the rendered files still open.
def _evidence(draft: Path, folder: Path) -> EvidenceFiles:
    dossier = dossier_dir(draft)
    spans, emits, problem = {}, True, None
    try:
        emits = evidence_appendix.genre_emits(recorded_genre(dossier))
        text = draft.read_text(encoding="utf-8")
        spans = evidence_appendix.quoted_spans(text, dossier, latex=citation_gate.is_latex(draft))
    except (OSError, UnicodeDecodeError) as exc:
        known = explained(exc)
        if known is None:
            raise
        problem = str(known)
    source_ns = evidence_appendix.newest_source(draft)
    files = [_evidence_file(draft, folder, fmt, source_ns) for fmt in FORMATS]
    old = OUT_OF_DATE if any(file["stale"] for file in files) else None
    return EvidenceFiles(
        files=files,
        papers=len(spans),
        quotes=sum(map(len, spans.values())),
        genre_emits=emits,
        problem=problem,
        said=old if spans or problem else NOT_QUOTED,
    )


def _files(draft: str) -> RenderedFiles:
    path = _draft(draft)
    folder = rendered_folder(path)
    draft_ns = path.stat().st_mtime_ns
    files = [_file(folder / f"{path.stem}.{fmt}", fmt, draft_ns) for fmt in FORMATS]
    return RenderedFiles(
        draft=draft,
        folder=draft_relpath(folder),
        draft_modified=iso_at(path),
        files=files,
        stale=any(entry["stale"] for entry in files),
        evidence=_evidence(path, folder),
    )


def _markdown(draft: str) -> RenderedMarkdown:
    path = _draft(draft)
    found = rendered_folder(path) / f"{path.stem}.md"
    if not found.is_file():
        raise NotFound(f"No rendered Markdown for {draft}.")
    text = with_math(path, found.read_text(encoding="utf-8"))
    return RenderedMarkdown(path=draft_relpath(found), text=text)


async def rendered_files(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _files, draft))


async def rendered_markdown(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _markdown, draft))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/rendered", rendered_files, methods=["GET"], response_model=None)
    app.add_api_route(
        "/api/draft/rendered/markdown", rendered_markdown, methods=["GET"], response_model=None
    )
