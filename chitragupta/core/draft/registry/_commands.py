"""`registry build`, `check` and `excerpt`: each builds its payload here;
`cli/draft/registry.py` prints it."""

import subprocess
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import events, results
from chitragupta.core.draft.registry import _apparatus, _markdown, _pages, _symbols, _terms
from chitragupta.core.draft.registry import RegistryProblems, build, excerpt, findings
from chitragupta.core.draft.registry._index_command import IndexTerms, write_index
from chitragupta.core.draft.render_output._errors import ConversionError
from chitragupta.core.draft.render_output._markdown_to_latex import markdown_to_latex
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional

# Each leaves as soon as its files are on disk, so a later write that
# fails still has the lines before it printed.
WRITTEN = "registries_written"
INDEX_TERMS = "registry_index_terms"
PAGE = "registry_page"


class PageEntry(TypedDict):
    target: str
    what: str
    written: bool


class RegistryBuildPayload(Envelope, results.Noted):
    written: list[str]
    accepted: list[str]
    skipped: list[str]
    index: IndexTerms | None
    pages: list[PageEntry]


class RegistryCheckPayload(Envelope, results.Noted):
    accepted: list[str]
    skipped: list[str]
    findings: list[list[str]]


class ExcerptTerm(TypedDict):
    term: str
    unit: str
    line: int
    definition: str
    markdown: str


# Only a resolved row is excerpted, so `key` and `label` are always set.
class ExcerptSymbol(TypedDict):
    symbol: str
    unit: str
    kind: Literal["link", "see", "text"]
    text: str
    note: str
    line: int
    typeset: str | None
    symbol_markdown: str
    note_markdown: str
    text_markdown: str
    key: str
    label: str


class RegistryExcerptPayload(Envelope, results.Noted):
    book: str
    terms: list[ExcerptTerm]
    symbols: list[ExcerptSymbol]
    anchors: list[str]


def _write_pages(built: dict, glossary: str | None, notation: str | None) -> list[PageEntry]:
    """The Glossary and List of Symbols, or a refusal that writes neither.

    A *build* refusing, not a check blocking (`registry check` exits 0):
    a page would silently drop terms or print a symbol as code (SOUL.md,
    "Atomic, or not at all").
    """
    problems = _terms.problem_findings(built) + _symbols.blocking(built)
    if problems:
        raise RegistryProblems(
            problems,
            f"{len(problems)} glossary bullet(s) or symbol row(s) cannot be printed; "
            "no page written.",
        )
    try:
        pages = _pages.render(built, markdown_to_latex)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ConversionError(str(exc)) from exc
    entries = []
    for target, text, what in zip((glossary, notation), pages, ("glossary", "symbol")):
        if target is None:
            continue
        if text is not None:
            _pages.write(Path(target), text)
        entry = PageEntry(target=target, what=what, written=text is not None)
        events.emit({"kind": PAGE, "page": entry})
        entries.append(entry)
    return entries


def _write_solutions(built: dict, target: str) -> PageEntry:
    """The Solutions page, or a refusal that writes nothing."""
    problems = _apparatus.problems(built)
    if problems:
        raise RegistryProblems(problems, f"{len(problems)} problem(s); no Solutions page written.")
    try:
        text = _pages.solutions_page(built, markdown_to_latex)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ConversionError(str(exc)) from exc
    if text is not None:
        _pages.write(Path(target), text)
    entry = PageEntry(target=target, what="solutions", written=text is not None)
    events.emit({"kind": PAGE, "page": entry})
    return entry


BUILD = Invocation(
    "draft registry build",
    Positional("book", kind="path"),
    Option("glossary", "--glossary", kind="path"),
    Option("notation", "--notation", kind="path"),
    Option("index", "--index", kind="path"),
    Option("solutions", "--solutions", kind="path"),
)


@results.command(BUILD)
def build_registry_build(
    book: str,
    *,
    glossary: str | None = None,
    notation: str | None = None,
    index: str | None = None,
    solutions: str | None = None,
) -> RegistryBuildPayload:
    built = build(book)
    written = [str(path) for path in _markdown.write(book, built)]
    payload = RegistryBuildPayload(
        written=written,
        accepted=built["accepted"],
        skipped=built["skipped"],
        index=None,
        pages=[],
    )
    events.emit({"kind": WRITTEN, "written": written, **_coverage_of(built)})
    if index:
        payload["index"] = write_index(book, built, Path(index))
        events.emit({"kind": INDEX_TERMS, "index": payload["index"]})
    if glossary or notation:
        payload["pages"] = _write_pages(built, glossary, notation)
    if solutions:
        payload["pages"].append(_write_solutions(built, solutions))
    return payload


def registry_build_verdict(payload: RegistryBuildPayload) -> int:
    """`--index` refusing its table still lets the pages be written."""
    return 1 if payload["index"] and payload["index"]["problems"] else 0


def _coverage_of(built: dict) -> dict:
    return {"accepted": built["accepted"], "skipped": built["skipped"]}


CHECK = Invocation("draft registry check", Positional("book", kind="path"))


@results.command(CHECK)
def build_registry_check(book: str) -> RegistryCheckPayload:
    """Reports, whatever it finds: a machine's reading of prose "reports and
    never blocks" (docs/ARCHITECTURE.md, Layer 4); the human sign-off
    decides (docs/WRITE-A-BOOK.md)."""
    built = build(book)
    found = [[kind, message] for kind, message in findings(built)]
    return RegistryCheckPayload(**_coverage_of(built), findings=found)


EXCERPT = Invocation("draft registry excerpt", Positional("book", kind="path"), Positional("unit"))


@results.command(EXCERPT)
def build_registry_excerpt(book: str, unit: str) -> RegistryExcerptPayload:
    slice_ = excerpt(book, unit)
    return RegistryExcerptPayload(
        book=book, terms=slice_["terms"], symbols=slice_["symbols"], anchors=slice_["anchors"]
    )
