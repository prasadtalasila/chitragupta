"""Step 7: `book.pdf` by LuaLaTeX and `bibtexu`, then the index, with the
log read before the PDF is believed."""

import re

# `_run` is the one patch point for launches, faked by tests here only.
from subprocess import CompletedProcess, run as _run
from pathlib import Path

from chitragupta.core import install, programs, tex_engine
from chitragupta.core.draft.book._context import Context, Outcome, Stop
from chitragupta.core.draft.book._types import BuiltPdf
from chitragupta.core.draft.registry import RegistryProblems
from chitragupta.core.draft.registry._index_command import build_registry_index

TOOLS = ("lualatex", "bibtexu")
NAME = "book"
TIMEOUT = 1800
_CITATION = re.compile(r"Citation `([^']+)' on page")
_FLOAT = re.compile(r"chitragupta float page: .+")
_WARNING = re.compile(r"^(?:LaTeX|Package \S+) Warning: (.+)$", re.MULTILINE)
_BIBTEX_ERRORS = re.compile(
    r"^\((There (?:was|were) \d+ error messages?|That was a fatal error)\)", re.MULTILINE
)
_PAGES = re.compile(r"Output written on \S+ \((\d+) pages?")
SHOWN_WARNINGS = 8


def missing_tools() -> list[str]:
    return [name for name in TOOLS if programs.resolve_program(name) is None]


def _read(folder: Path, suffix: str) -> str:
    path = folder / f"{NAME}{suffix}"
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def _launch(ctx: Context, program: str, *args: str) -> CompletedProcess[bytes]:
    # A chapter is someone else's text (#823): every TeX start behind the
    # project's read fence and environment, `max_print_line` included (#496).
    return _run(
        [programs.require_program(program), *args],
        cwd=ctx.folder,
        capture_output=True,
        check=False,
        timeout=TIMEOUT,
        env=tex_engine.engine_env(),
    )


def _lualatex(ctx: Context) -> None:
    done = _launch(
        ctx, "lualatex", *tex_engine.engine_opts(), "-interaction=nonstopmode", f"{NAME}.tex"
    )
    if done.returncode:
        log = _read(ctx.folder, ".log").splitlines()
        first = next((i for i, line in enumerate(log) if line.startswith("!")), None)
        shown = log[first : first + 4] if first is not None else log[-4:]
        raise Stop(f"lualatex stopped ({NAME}.log has the whole error).", None, shown)


def _bibtexu(ctx: Context) -> None:
    _launch(ctx, "bibtexu", NAME)
    blg = _read(ctx.folder, ".blg")
    failed = _BIBTEX_ERRORS.search(blg)
    if not blg or failed:
        why = failed.group(1) if failed else "it wrote no book.blg"
        raise Stop(f"bibtexu failed: {why}.", None, blg.splitlines()[-6:])


def _index(ctx: Context) -> str:
    try:
        payload = build_registry_index(str(ctx.book), idx=str(ctx.folder / f"{NAME}.idx"))
    except RegistryProblems as exc:
        raise Stop(
            "the index could not be built.", "chapters", [f"[{k}] {m}" for k, m in exc.problems]
        ) from exc
    return f"index built: {payload['entries']} entries"


def _passes(ctx: Context) -> list[str]:
    _lualatex(ctx)
    _bibtexu(ctx)
    _lualatex(ctx)
    _lualatex(ctx)
    if not ctx.index_terms:
        return []
    said = _index(ctx)
    _lualatex(ctx)
    return [said]


def _checked(ctx: Context) -> tuple[list[str], int | None]:
    log = _read(ctx.folder, ".log")
    dropped = sorted(set(_CITATION.findall(log)))
    if dropped:
        raise Stop(
            f"{len(dropped)} citation(s) did not reach the bibliography.",
            "chapters",
            [f"Citation not in the bibliography: {key}" for key in dropped],
        )
    warnings = list(dict.fromkeys(_WARNING.findall(log)))
    lines = [*_FLOAT.findall(log), *warnings[:SHOWN_WARNINGS]]
    pages = _PAGES.search(log)
    return lines, int(pages.group(1)) if pages else None


def build(ctx: Context) -> Outcome:
    if not ctx.pdf:
        return Outcome("skipped", "not selected (--no-pdf)")
    missing = missing_tools()
    if missing:
        return Outcome(
            "skipped",
            f"{' and '.join(missing)} not found, so no PDF; book.tex is built. "
            f"Install TeX Live with {install.remedy('os-deps')}.",
        )
    (ctx.folder / f"{NAME}.pdf").unlink(missing_ok=True)
    try:
        said = _passes(ctx)
        lines, pages = _checked(ctx)
    except Stop:
        (ctx.folder / f"{NAME}.pdf").unlink(missing_ok=True)
        raise
    ctx.status.doc["pdf"] = BuiltPdf(path=f"{NAME}.pdf", pages=pages)
    summary = ", ".join([f"{pages} pages" if pages else "built", *said])
    return Outcome("warn" if lines else "ok", summary, lines)
