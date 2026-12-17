from pathlib import Path

import pytest

from chitragupta.core.draft.book import _fragments, _split
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE
AUX = r"""\relax
\zref@newlabel{cg-start-preface}{\default{1}\page{1}\abspage{3}}
\zref@newlabel{cg-end-preface}{\default{1}\page{2}\abspage{5}}
\zref@newlabel{cg-start-ch-cost}{\default{2}\page{3}\abspage{7}}
\zref@newlabel{cg-end-ch-cost}{\default{2}\page{4}\abspage{8}}
\zref@newlabel{cg-start-ch-what}{\default{3}\page{5}\abspage{9}}
\zref@newlabel{cg-start-app-install}{\default{4}\page{9}\abspage{20}}
\zref@newlabel{cg-end-app-install}{\default{4}\page{9}\abspage{19}}
"""


class Poppler:
    def __init__(self, monkeypatch):
        self.calls = []
        monkeypatch.setattr(_split.programs, "resolve_program", lambda name: f"/bin/{name}")
        monkeypatch.setattr(_split.programs, "require_program", lambda name: name)
        monkeypatch.setattr(_split, "_run", self)

    def __call__(self, argv, **options):
        self.calls.append(argv)
        if argv[0] == "pdfseparate":
            first, last, pattern = int(argv[2]), int(argv[4]), Path(argv[6])
            for page in range(first, last + 1):
                (pattern.parent / f"page-{page}.pdf").write_bytes(b"page %d" % page)
        else:
            Path(argv[-1]).write_bytes(b"+".join(Path(each).read_bytes() for each in argv[1:-1]))


@pytest.fixture
def ctx(signed_book, monkeypatch):
    ctx = book_kit.context(signed_book)
    book_kit.write_units(signed_book)
    for entry in ctx.plan.units:
        ctx.chapters[entry.unit] = _fragments._chapter(
            entry, book_kit.draft(signed_book, entry.unit)
        )
    (ctx.folder / "book.pdf").write_bytes(b"book")
    (ctx.folder / "book.aux").write_text(AUX, encoding="utf-8")
    ctx.status.doc["pdf"] = {"path": "book.pdf", "pages": 25}
    return ctx


def test_with_no_pdf_there_is_nothing_to_cut(ctx):
    ctx.status.doc["pdf"] = None
    outcome = _split.split(ctx)
    assert (outcome.state, outcome.summary) == ("skipped", "there is no book.pdf to cut")


def test_missing_poppler_tools_skip_the_split_by_name_and_name_the_remedy(ctx, monkeypatch):
    monkeypatch.setattr(_split.programs, "resolve_program", lambda name: None)
    outcome = _split.split(ctx)
    assert outcome.state == "skipped"
    assert outcome.summary.startswith("pdfseparate and pdfunite not found.")
    assert "chitragupta install os-deps" in outcome.summary


def test_each_chapter_is_cut_by_the_pages_its_markers_recorded(ctx, monkeypatch):
    poppler = Poppler(monkeypatch)
    _split.split(ctx)
    ranges = {
        unit: (chapter["first_page"], chapter["last_page"], chapter["pdf"])
        for unit, chapter in ctx.chapters.items()
    }
    assert ranges["preface"] == (3, 4, "pdf/01-preface.pdf")
    assert ranges["ch-cost"] == (7, 7, "pdf/02-ch-cost.pdf")
    assert ranges["ch-what"] == (9, 25, "pdf/03-ch-what.pdf")
    assert ranges["app-install"] == (None, None, None)
    assert [call[0] for call in poppler.calls] == [
        "pdfseparate",
        "pdfunite",
        "pdfseparate",
        "pdfseparate",
        "pdfunite",
    ]
    assert (ctx.folder / "pdf" / "01-preface.pdf").read_bytes() == b"page 3+page 4"
    assert (ctx.folder / "pdf" / "02-ch-cost.pdf").read_bytes() == b"page 7"


def test_a_chapter_with_no_start_marker_or_an_end_before_its_start_is_reported(ctx, monkeypatch):
    Poppler(monkeypatch)
    outcome = _split.split(ctx)
    assert outcome.state == "warn"
    assert outcome.summary == "3 of 5 cut from book.pdf"
    assert outcome.lines == [
        f"{unit}: its page range is unknown, so it has no PDF of its own."
        for unit in ("sec-one", "app-install")
    ]


def test_a_pdf_from_an_earlier_cut_is_removed_first(ctx, monkeypatch):
    Poppler(monkeypatch)
    old = ctx.folder / "pdf"
    old.mkdir()
    (old / "99-gone.pdf").write_bytes(b"old")
    _split.split(ctx)
    assert not (old / "99-gone.pdf").exists()


def test_the_names_sort_in_book_order():
    assert [_split.file_name(n, "u") for n in (1, 10)] == ["01-u.pdf", "10-u.pdf"]


def test_a_last_page_nobody_recorded_is_the_books_own_when_the_count_is_known():
    marks = {"cg-start-u": 5}
    assert _split._range(marks, "u", 9) == (5, 9)
    assert _split._range(marks, "u", None) is None


def test_a_chapter_whose_cut_fails_records_no_path_to_a_file_that_is_not_there(ctx, monkeypatch):
    import subprocess

    def fail(argv, **options):
        raise subprocess.CalledProcessError(1, argv)

    monkeypatch.setattr(_split.programs, "resolve_program", lambda name: f"/bin/{name}")
    monkeypatch.setattr(_split.programs, "require_program", lambda name: name)
    monkeypatch.setattr(_split, "_run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        _split.split(ctx)
    first = ctx.chapters["preface"]
    assert (first["pdf"], first["first_page"], first["last_page"]) == (None, None, None)
