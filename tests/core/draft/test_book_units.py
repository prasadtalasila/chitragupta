import pytest

from chitragupta.core.draft.book import _gate, _registries, _units
from chitragupta.core.draft.book._context import Stop
from chitragupta.core.draft.spec import spec_path
from chitragupta.core.draft.spec._commands import build_spec_sign
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


@pytest.fixture
def book(signed_book):
    book_kit.write_units(signed_book)
    return signed_book


def _stop(ctx):
    with pytest.raises(Stop) as stopped:
        _units.check(ctx)
    return stopped.value


def test_a_signed_outline_with_every_chapter_accepted_and_an_author_goes_on(book):
    book_kit.accept_units(book)
    outcome = _units.check(book_kit.context(book))
    assert (outcome.state, outcome.summary) == ("ok", "5 of 5 chapters accepted, author A. Author")


def test_an_outline_nobody_signed_stops_at_the_outline_stage(isolated_config, example_ledger):
    from tests.kits.book import write_book_spec

    book = write_book_spec(isolated_config.DRAFTS_DIR / "twins", book_kit.OUTLINE)
    stop = _stop(book_kit.context(book))
    assert (stop.stage, str(stop)) == (
        "outline",
        "Nobody has signed this outline. Sign it on the Outline stage.",
    )


def test_an_outline_changed_after_it_was_signed_stops_at_the_outline_stage(book):
    spec_path(book).write_text(book_kit.OUTLINE + "\nA late thought.\n", encoding="utf-8")
    stop = _stop(book_kit.context(book))
    assert stop.stage == "outline" and "changed after it was signed" in str(stop)


def test_every_chapter_not_accepted_is_named_and_the_stage_is_chapters(book):
    book_kit.accept_units(book, ("preface", "ch-cost"))
    stop = _stop(book_kit.context(book))
    assert (stop.stage, str(stop)) == ("chapters", "3 chapter(s) are not accepted.")
    assert "Chapter not accepted: What a twin is (ch-what): drafted" in stop.lines
    assert not any("preface" in line for line in stop.lines)


def test_a_book_with_no_author_anywhere_stops_and_invents_none(book):
    book_kit.accept_units(book)
    stop = _stop(book_kit.context(book, author=None))
    assert stop.stage == "outline" and "Nothing is invented." in str(stop)


def test_registry_check_reports_every_finding_and_stops_nothing(book):
    book_kit.accept_units(book)
    outcome = _registries.check(book_kit.context(book))
    assert outcome.state == "warn" and outcome.lines
    assert all(line.startswith("[") for line in outcome.lines)
    assert "read 5 accepted unit(s), skipped 0" in outcome.summary


def test_registry_check_with_nothing_to_report_is_ok(book, monkeypatch):
    book_kit.accept_units(book)
    monkeypatch.setattr(
        _registries,
        "build_registry_check",
        lambda _book: {"findings": [], "accepted": ["a"], "skipped": []},
    )
    outcome = _registries.check(book_kit.context(book))
    assert (outcome.state, outcome.summary) == (
        "ok",
        "no findings; read 1 accepted unit(s), skipped 0",
    )


def test_the_gate_on_book_tex_passes_a_book_that_cites_nothing_itself(book):
    ctx = book_kit.context(book)
    (ctx.folder / "book.tex").write_text("\\documentclass{book}\n", encoding="utf-8")
    assert _gate.gate(ctx).summary == "0 citations, 0 unknown"


def test_the_gate_stops_on_a_key_the_ledger_cannot_support_and_names_the_line(book):
    ctx = book_kit.context(book)
    (ctx.folder / "book.tex").write_text("Text \\citep{not_a_real_key_2000}\n", encoding="utf-8")
    with pytest.raises(Stop) as stopped:
        _gate.gate(ctx)
    assert stopped.value.stage == "chapters"
    assert stopped.value.lines == ["Line 1: not_a_real_key_2000"]


def test_a_key_with_a_ledger_row_but_no_parsed_pdf_names_its_status(book, monkeypatch):
    ctx = book_kit.context(book)
    (ctx.folder / "book.tex").write_text("x\n", encoding="utf-8")
    monkeypatch.setattr(
        _gate,
        "build_gate",
        lambda _paths: {
            "files": [
                {
                    "ok": False,
                    "citations": 1,
                    "unknown": [{"line": 4, "citekey": "k", "status": "no_pdf"}],
                }
            ]
        },
    )
    with pytest.raises(Stop) as stopped:
        _gate.gate(ctx)
    assert stopped.value.lines == ["Line 4: k (no_pdf)"]


def test_a_section_renamed_in_a_re_signed_outline_stops_the_assembly(book):
    book_kit.accept_units(book)
    changed = book_kit.OUTLINE.replace("#### The data half", "#### The link half")
    spec_path(book).write_text(changed, encoding="utf-8")
    build_spec_sign(str(book))
    stop = _stop(book_kit.context(book))
    assert stop.stage == "chapters"
    assert stop.lines == ["Chapter not accepted: What a twin is (ch-what): stale"]
