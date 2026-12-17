import shutil
import subprocess

import pytest

from chitragupta.core import config
from chitragupta.core.draft.book._run import build_book_assemble
from chitragupta.core.draft.spec._pipeline import book_tex
from tests.conftest import (
    needs_poppler,
    needs_tikz,
    pandoc_available,
    pdf_text,
    pdftotext_available,
)
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE.split("### Glossary {#glossary}")[0]
BIB = (
    "@article{smith_example_2024,\n  author = {Smith, Sam},\n  title = {An Example},\n"
    "  journal = {Example Journal},\n  year = {2024}\n}\n"
)

pytestmark = [
    pytest.mark.slow,
    needs_tikz,
    needs_poppler,
    pytest.mark.skipif(
        not (pandoc_available and pdftotext_available and shutil.which("bibtexu")),
        reason="needs pandoc, pdftotext and bibtexu",
    ),
]


def _pages(pdf) -> int:
    shown = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True)
    return int(shown.stdout.split("Pages:")[1].split()[0])


def test_a_real_book_is_built_and_cut_into_one_pdf_per_chapter(signed_book):
    config.BIB_FILE_PATH.write_text(BIB, encoding="utf-8")
    book_kit.write_units(signed_book)
    book_kit.accept_units(signed_book)
    payload = build_book_assemble(str(signed_book))
    assert payload["state"] == "done", [
        (step["id"], step["state"], step["summary"], step["lines"]) for step in payload["steps"]
    ]
    folder = book_tex(signed_book).parent
    assert payload["pdf"]["pages"] == _pages(folder / "book.pdf")
    for chapter in payload["chapters"]:
        assert chapter["first_page"] and chapter["last_page"] >= chapter["first_page"]
        cut = folder / chapter["pdf"]
        assert _pages(cut) == chapter["last_page"] - chapter["first_page"] + 1
        assert chapter["id"] in pdf_text(cut)
        assert (folder / chapter["md"]).is_file() and (folder / chapter["docx"]).is_file()
