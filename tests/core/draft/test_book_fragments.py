from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core import events
from chitragupta.core.draft.book import _fragments
from chitragupta.core.draft.book._context import Stop
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


class Renders:
    def __init__(self, monkeypatch, notes=(), heading="\\chapter{%s}\n", trusting=True):
        self.calls = []
        self.notes, self.heading = notes, heading
        monkeypatch.setattr(_fragments, "render_draft", self)
        if trusting:
            monkeypatch.setattr(_fragments.units, "state", lambda book, unit: "accepted")

    def __call__(self, path, output_format, **options):
        self.calls.append((Path(path).stem, output_format, options))
        for note in self.notes:
            events.note(note)
        target = Path(path).with_suffix(".tex")
        target = target.parent.parent.parent / "rendered" / target.parent.name / target.name
        target.parent.mkdir(parents=True, exist_ok=True)
        stem = Path(path).stem
        declared = () if "section" in self.heading else book_kit.SECTIONS.get(stem, ())
        sections = "".join(f"\\section{{{title}}}\n" for title in declared)
        target.write_text(f"{self.heading % stem}Body.\n{sections}", encoding="utf-8")
        return target


def test_each_unit_is_converted_as_a_fragment_and_labelled_after_its_chapter(
    accepted_book, monkeypatch
):
    renders = Renders(monkeypatch)
    ctx = book_kit.context(accepted_book)
    outcome = _fragments.convert_all(ctx)
    assert (outcome.state, outcome.summary) == ("ok", "5 of 5 chapters converted")
    assert [call[0] for call in renders.calls] == list(book_kit.UNITS)
    text = ctx.fragments["ch-what"].read_text(encoding="utf-8")
    assert text.startswith("\\chapter{ch-what}\\label{ch-what}\\zlabel{cg-start-ch-what}\n")


def test_a_retrofitted_chapter_gets_its_units_label_and_its_own_id(accepted_book, monkeypatch):
    Renders(monkeypatch)
    ctx = book_kit.context(accepted_book)
    _fragments.convert_all(ctx)
    text = ctx.fragments["sec-one"].read_text(encoding="utf-8")
    assert text.startswith(
        "\\chapter{sec-one}\\label{sec-one}\\label{ch-one}\\zlabel{cg-start-sec-one}"
    )


def test_only_chapters_and_appendices_carry_index_terms_and_lose_their_solutions(
    accepted_book, monkeypatch
):
    renders = Renders(monkeypatch)
    ctx = book_kit.context(accepted_book)
    ctx.index_terms = True
    _fragments.convert_all(ctx)
    by_unit = {unit: options for unit, _, options in renders.calls}
    assert (
        by_unit["preface"]["index_terms"] is None and by_unit["preface"]["omit_solutions"] is False
    )
    for unit in ("ch-cost", "app-install"):
        assert by_unit[unit]["index_terms"].endswith("index-terms.json")
        assert by_unit[unit]["omit_solutions"] is True
    assert all(options["fragment"] is True for options in by_unit.values())


def test_a_book_that_prints_solutions_at_the_end_of_each_chapter_keeps_them(
    accepted_book, monkeypatch
):
    renders = Renders(monkeypatch)
    ctx = book_kit.context(accepted_book)
    ctx.plan = replace(ctx.plan, solutions="chapter-end")
    _fragments.convert_all(ctx)
    assert not any(options["omit_solutions"] for _, _, options in renders.calls)


def test_what_a_fragment_says_the_book_must_load_is_collected_and_still_printed(
    accepted_book, monkeypatch
):
    notes = [
        "[tikz-libraries] fit,positioning -- a fragment has no preamble",
        "[floats] chitragupta-floats.tex copied beside the fragment",
        "[check] chitragupta-check.tex copied beside the fragment",
        "[unicode] chitragupta-lualatex.tex and chitragupta-unicode.sty copied",
        "[figure] something else",
    ]
    Renders(monkeypatch, notes)
    ctx = book_kit.context(accepted_book)
    seen = []
    with events.sink(seen.append):
        _fragments.convert_all(ctx)
    assert ctx.libraries == {"fit", "positioning"}
    assert ctx.includes == {"floats", "check", "unicode"}
    assert len([event for event in seen if event["text"].startswith("[figure]")]) == 5


def test_a_unit_drafted_as_tex_is_copied_and_labelled_like_the_rest(accepted_book, monkeypatch):
    Renders(monkeypatch)
    (accepted_book / "ch-cost.md").unlink()
    (accepted_book / "ch-cost.tex").write_text(
        "\\chapter{Cost}\nBody \\citep{smith_example_2024}.\n", "utf-8"
    )
    ctx = book_kit.context(accepted_book)
    _fragments.convert_all(ctx)
    copied = (ctx.folder / "ch-cost.tex").read_text(encoding="utf-8")
    assert copied.startswith("\\chapter{Cost}\\label{ch-cost}\\zlabel{cg-start-ch-cost}\n")
    assert (
        (accepted_book / "ch-cost.tex")
        .read_text(encoding="utf-8")
        .startswith("\\chapter{Cost}\nBody")
    )


def test_a_title_pandoc_wrapped_still_takes_its_labels(accepted_book, monkeypatch):
    Renders(monkeypatch, heading="\\chapter{A long title that pandoc\nwraps %s}\n")
    ctx = book_kit.context(accepted_book)
    outcome = _fragments.convert_all(ctx)
    assert outcome.state == "ok"
    text = ctx.fragments["ch-cost"].read_text(encoding="utf-8")
    assert text.startswith(
        "\\chapter{A long title that pandoc\nwraps ch-cost}\\label{ch-cost}\\zlabel"
    )


def test_a_chapter_that_cannot_take_labels_is_reported_and_left_as_it_was(
    accepted_book, monkeypatch
):
    Renders(monkeypatch, heading="\\chapter{A %s\n")
    ctx = book_kit.context(accepted_book)
    outcome = _fragments.convert_all(ctx)
    assert outcome.state == "warn" and len(outcome.lines) == 5
    assert outcome.lines[0] == (
        "preface: no labels placed, so it is not cut for the Read page (its \\chapter never closes)."
    )


def test_an_authors_own_chapter_over_two_lines_is_left_alone(accepted_book, monkeypatch):
    Renders(monkeypatch)
    (accepted_book / "ch-cost.md").unlink()
    (accepted_book / "ch-cost.tex").write_text("\\chapter{A\nB}\nBody.\n", encoding="utf-8")
    ctx = book_kit.context(accepted_book)
    outcome = _fragments.convert_all(ctx)
    assert outcome.lines == [
        "ch-cost: no labels placed, so it is not cut for the Read page (its \\chapter spans lines)."
    ]
    assert (ctx.folder / "ch-cost.tex").read_text(encoding="utf-8") == "\\chapter{A\nB}\nBody.\n"


def test_every_chapter_is_recorded_with_what_its_formats_are_built_from(accepted_book, monkeypatch):
    Renders(monkeypatch)
    ctx = book_kit.context(accepted_book)
    _fragments.convert_all(ctx)
    cost = ctx.chapters["ch-cost"]
    assert (cost["id"], cost["title"], cost["matter"], cost["part"], cost["tex"]) == (
        "ch-cost",
        "What a twin costs",
        "main",
        "part-i",
        "ch-cost.tex",
    )
    assert ctx.chapters["preface"]["matter"] == "front"
    assert ctx.chapters["app-install"]["matter"] == "appendices"
    assert len({chapter["inputs"] for chapter in ctx.chapters.values()}) == 5
    assert cost["pdf"] is None and cost["first_page"] is None


def test_an_id_two_units_use_stops_the_run_before_anything_is_converted(accepted_book, monkeypatch):
    renders = Renders(monkeypatch)
    for unit in ("ch-cost", "ch-what"):
        with (accepted_book / f"{unit}.md").open("a", encoding="utf-8") as handle:
            handle.write(
                "\n<!-- table: shared -->\n\n<!-- equation: e -->\n\n<!-- figure: figures/f -->\n"
            )
    with (accepted_book / "ch-cost.md").open("a", encoding="utf-8") as handle:
        handle.write("\n<!-- table: shared -->\n<!-- table: only-here -->\n")
    with pytest.raises(Stop) as stopped:
        _fragments.convert_all(book_kit.context(accepted_book))
    assert stopped.value.stage == "chapters"
    assert stopped.value.lines == [
        "equation `e` is used by ch-cost, ch-what; rename it in all but one unit",
        "figure `figures/f` is used by ch-cost, ch-what; rename it in all but one unit",
        "table `shared` is used by ch-cost, ch-what; rename it in all but one unit",
    ]
    assert renders.calls == []


class EditsWhileRendering(Renders):
    def __call__(self, path, output_format, **options):
        if Path(path).stem == "ch-what":
            with Path(path).open("a", encoding="utf-8") as handle:
                handle.write("\nAn edit nobody accepted.\n")
        return super().__call__(path, output_format, **options)


def test_a_unit_edited_during_assembly_stops_it_and_leaves_no_fragment(accepted_book, monkeypatch):
    EditsWhileRendering(monkeypatch, trusting=False)
    ctx = book_kit.context(accepted_book)
    with pytest.raises(Stop) as stopped:
        _fragments.convert_all(ctx)
    assert stopped.value.stage == "chapters"
    assert stopped.value.lines == [
        "Chapter changed during assembly: What a twin is (ch-what): "
        "stale: draft changed since accepted"
    ]
    assert "ch-what" in str(stopped.value)
    assert not (ctx.folder / "ch-what.tex").exists()
    assert (ctx.folder / "ch-cost.tex").is_file()
    assert "ch-what" not in ctx.chapters


def test_a_unit_edited_before_conversion_stops_it_too(accepted_book, monkeypatch):
    renders = Renders(monkeypatch, trusting=False)
    ctx = book_kit.context(accepted_book)
    with (accepted_book / "preface.md").open("a", encoding="utf-8") as handle:
        handle.write("\nLate words.\n")
    with pytest.raises(Stop):
        _fragments.convert_all(ctx)
    assert [call[0] for call in renders.calls] == ["preface"]
    assert not (ctx.folder / "preface.tex").exists()


def _what_as_tex(accepted_book, sections):
    (accepted_book / "ch-what.md").unlink()
    (accepted_book / "ch-what.tex").write_text("\\chapter{What}\n" + sections, encoding="utf-8")


def test_a_chapters_sections_take_their_outline_ids_as_labels(accepted_book, monkeypatch):
    Renders(monkeypatch)
    _what_as_tex(accepted_book, "\\section{The model half}\nx\n\\section{The data half}\n")
    ctx = book_kit.context(accepted_book)
    assert _fragments.convert_all(ctx).state == "ok"
    text = ctx.fragments["ch-what"].read_text(encoding="utf-8")
    assert "\\section{The model half}\\label{sec-model}\n" in text
    assert "\\section{The data half}\\label{sec-data}\n" in text


def test_a_references_section_the_fragment_drops_takes_no_label(accepted_book, monkeypatch):
    Renders(monkeypatch, heading="\\chapter{%s}\n\\section{The model half}\n")
    text = (accepted_book / "ch-what.md").read_text(encoding="utf-8")
    (accepted_book / "ch-what.md").write_text(
        text.replace("## The data half", "## References"), encoding="utf-8"
    )
    ctx = book_kit.context(accepted_book)
    what = next(entry for entry in ctx.plan.units if entry.unit == "ch-what")
    ctx.plan = replace(ctx.plan, units=(what,))
    assert _fragments.convert_all(ctx).state == "ok"
    placed = ctx.fragments["ch-what"].read_text(encoding="utf-8")
    assert "\\section{The model half}\\label{sec-model}\n" in placed
    assert "sec-data" not in placed


def test_a_chapter_whose_sections_cannot_be_labelled_is_reported(accepted_book, monkeypatch):
    Renders(monkeypatch)
    _what_as_tex(accepted_book, "\\section{The model half}\n")
    ctx = book_kit.context(accepted_book)
    outcome = _fragments.convert_all(ctx)
    assert outcome.state == "warn"
    assert outcome.lines == [
        "ch-what: its sections took no labels, so a link to one does not resolve "
        "(it has 1 section(s) where the outline has 2)."
    ]
