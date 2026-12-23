"""What the assembly left in the rendered folder, by name relative to it."""

from pathlib import Path

from chitragupta.core.draft.book._context import Context
from chitragupta.core.draft.book._types import BuiltFile, FileKind
from chitragupta.core.mtime import iso_at

NAMED: tuple[tuple[str, FileKind], ...] = (
    ("book.pdf", "book_pdf"),
    ("book.tex", "book_tex"),
    ("book.md", "book_md"),
    ("bibliography.bib", "bibliography"),
    ("preamble.tex", "preamble"),
    ("copyright.tex", "copyright"),
    ("glossary.tex", "glossary"),
    ("notation.tex", "notation"),
    ("solutions.tex", "solutions"),
    ("index-terms.json", "index"),
)


def _file(folder: Path, name: str, kind: FileKind, unit: str | None = None) -> BuiltFile | None:
    path = folder / name
    if not path.is_file():
        return None
    return BuiltFile(
        path=name, kind=kind, unit=unit, size=path.stat().st_size, modified=iso_at(path)
    )


def clear_pdfs(folder: Path) -> None:
    (folder / "book.pdf").unlink(missing_ok=True)
    for old in (folder / "pdf").glob("*.pdf"):
        old.unlink()


def built_files(ctx: Context) -> list[BuiltFile]:
    wanted: list[tuple[str, FileKind, str | None]] = [
        (name, kind, None)
        for name, kind in NAMED
        if kind != "book_pdf" or ctx.status.doc["pdf"] is not None
    ]
    for unit, chapter in ctx.chapters.items():
        wanted.append((f"{unit}.tex", "fragment", unit))
        wanted += [
            (chapter[key], kind, unit)
            for key, kind in (
                ("pdf", "chapter_pdf"),
                ("md", "chapter_md"),
                ("docx", "chapter_docx"),
            )
            if chapter[key]
        ]
    found = (_file(ctx.folder, name, kind, unit) for name, kind, unit in wanted)
    return [each for each in found if each is not None]
