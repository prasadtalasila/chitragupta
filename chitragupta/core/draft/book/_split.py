"""Step 8: one PDF per chapter, preface and appendix, cut from `book.pdf`
by the page range its markers recorded, so the numbering is the book's."""

import re
import shutil

# `_run` is the one patch point for launches, faked by tests here only.
from subprocess import run as _run
import tempfile
from pathlib import Path

from chitragupta.core import install, programs
from chitragupta.core.draft.book import _labels
from chitragupta.core.draft.book._context import Context, Outcome
from chitragupta.core.draft.book._plan import Entry
from chitragupta.core.draft.book._types import BuiltChapter

FOLDER = "pdf"
_MARK = re.compile(r"\\zref@newlabel\{([^}]+)\}\{[^\n]*?\\abspage\{(\d+)\}")


def file_name(number: int, unit: str) -> str:
    return f"{number:02d}-{unit}.pdf"


def _cut(source: Path, first: int, last: int, target: Path) -> None:
    with tempfile.TemporaryDirectory() as work:
        pattern = str(Path(work) / "page-%d.pdf")
        _run(
            [
                programs.require_program("pdfseparate"),
                "-f",
                str(first),
                "-l",
                str(last),
                str(source),
                pattern,
            ],
            check=True,
            capture_output=True,
        )
        pages = [Path(work) / f"page-{n}.pdf" for n in range(first, last + 1)]
        if len(pages) == 1:
            shutil.copyfile(pages[0], target)
        else:
            _run(
                [programs.require_program("pdfunite"), *map(str, pages), str(target)],
                check=True,
                capture_output=True,
            )


def _range(marks: dict[str, int], unit: str, pages: int | None) -> tuple[int, int] | None:
    first = marks.get(_labels.START + unit)
    after = marks.get(_labels.END + unit)
    last = after - 1 if after is not None else pages
    if first is None or last is None or last < first:
        return None
    return first, last


def _record(chapter: BuiltChapter, entry: Entry, number: int, found: tuple[int, int]) -> None:
    chapter["first_page"], chapter["last_page"] = found
    chapter["pdf"] = f"{FOLDER}/{file_name(number, entry.unit)}"


def split(ctx: Context) -> Outcome:
    built = ctx.status.doc["pdf"]
    if built is None:
        return Outcome("skipped", "there is no book.pdf to cut")
    missing = [
        name for name in ("pdfseparate", "pdfunite") if programs.resolve_program(name) is None
    ]
    if missing:
        return Outcome(
            "skipped",
            f"{' and '.join(missing)} not found. Install poppler with {install.remedy('os-deps')}.",
        )
    aux = (ctx.folder / "book.aux").read_text(encoding="utf-8", errors="replace")
    marks = {name: int(page) for name, page in _MARK.findall(aux)}
    out = ctx.folder / FOLDER
    out.mkdir(exist_ok=True)
    for old in out.glob("*.pdf"):
        old.unlink()
    left = []
    for number, entry in enumerate(ctx.plan.units, 1):
        found = _range(marks, entry.unit, built["pages"])
        if found is None:
            left.append(f"{entry.unit}: its page range is unknown, so it has no PDF of its own.")
            continue
        _record(ctx.chapters[entry.unit], entry, number, found)
        _cut(
            ctx.folder / built["path"], *found, ctx.folder / FOLDER / file_name(number, entry.unit)
        )
    cut = len(ctx.plan.units) - len(left)
    return Outcome(
        "warn" if left else "ok", f"{cut} of {len(ctx.plan.units)} cut from book.pdf", left
    )
