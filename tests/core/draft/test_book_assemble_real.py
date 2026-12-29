import shutil
import subprocess

import pytest

from chitragupta.core import config
from chitragupta.core.draft.book._run import build_book_assemble
from chitragupta.core.draft.spec._commands import build_spec_sign
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.draft.unit._commands import build_unit_accept
from tests.conftest import needs_poppler, needs_tikz, pandoc_available, pdftotext_available
from tests.core.draft import book_kit
from tests.kits.book import write_book_spec, write_unit_glossary
from tests.kits.draft import pdf_text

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


UNCITED_SPEC = """# Uncited

- solutions: none
- author: A. Author

## Front matter {#front}

### Glossary {#glossary}

## Part I: Foundations {#part-i}

### One {#ch-one}

#### Before you start {#sec-start}

#### The data half {#sec-data}

### Two {#ch-two}
"""
ONE = "# One\n\n## Before you start\n\nText.\n\n## The data half {#sec-data}\n\nText.\n"
TWO = "# Two\n\nSee [the start](#sec-start), [the data](#sec-data) and\nSection \\ref{sec-start}.\n"


def test_a_book_that_cites_nothing_builds_with_its_section_links_and_one_part_number(signed_book):
    write_book_spec(signed_book, UNCITED_SPEC)
    build_spec_sign(str(signed_book))
    for name, text in {"ch-one": ONE, "ch-two": TWO}.items():
        (signed_book / f"{name}.md").write_text(text, encoding="utf-8")
        write_unit_glossary(signed_book / f"{name}.md", f"- **{name}** -- a term {name} defines")
        build_unit_accept(str(signed_book), name, sources=[])
    payload = build_book_assemble(str(signed_book))
    assert payload["state"] == "done", [
        (step["id"], step["summary"], step["lines"]) for step in payload["steps"]
    ]
    folder = book_tex(signed_book).parent
    aux = (folder / "book.aux").read_text(encoding="utf-8")
    log = (folder / "book.log").read_text(encoding="utf-8", errors="replace")
    printed = " ".join(pdf_text(folder / "book.pdf").split())
    assert aux.count("\\newlabel{sec-start}") == aux.count("\\newlabel{sec-data}") == 1
    assert "undefined" not in log and "multiply defined" not in log
    assert "Section 1.1" in printed
    assert "Foundations" in printed and "Part I: Foundations" not in printed
    assert printed.count("a term ch-one defines") == 1
    assert "Bibliography" not in printed
