from pathlib import Path

import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core.draft.book import _formats, _fragments
from chitragupta.core.refusals import Refusal
from tests.conftest import add_citable, make_reference
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


class Renders:
    def __init__(self, monkeypatch, refuse=()):
        self.calls, self.refuse = [], set(refuse)
        monkeypatch.setattr(_formats, "render_draft", self)

    def __call__(self, path, output_format, output_dir):
        self.calls.append((Path(path).stem, output_format))
        if (Path(path).stem, output_format) in self.refuse:
            raise Refusal("pandoc failed: no good\nsecond line")
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{Path(path).stem}.{output_format}").write_text("x", encoding="utf-8")


@pytest.fixture
def ctx(signed_book):
    book_kit.write_units(signed_book)
    ctx = book_kit.context(signed_book)
    for entry in ctx.plan.units:
        ctx.chapters[entry.unit] = _fragments._chapter(
            entry, book_kit.draft(signed_book, entry.unit)
        )
    return ctx


def test_each_chapter_is_rendered_to_markdown_and_word_in_the_formats_folder(ctx, monkeypatch):
    renders = Renders(monkeypatch)
    outcome = _formats.formats(ctx)
    assert (outcome.state, outcome.summary) == (
        "ok",
        "5 rendered, 0 unchanged since the last assembly, 0 failed",
    )
    assert len(renders.calls) == 10
    cost = ctx.chapters["ch-cost"]
    assert (cost["md"], cost["docx"]) == ("formats/ch-cost.md", "formats/ch-cost.docx")
    assert (ctx.folder / "formats" / "ch-cost.docx").is_file()


def _previous(ctx):
    return {"chapters": [dict(chapter) for chapter in ctx.chapters.values()]}


def test_a_chapter_whose_inputs_and_files_are_what_the_last_assembly_left_is_skipped(
    ctx, monkeypatch
):
    Renders(monkeypatch)
    _formats.formats(ctx)
    ctx.previous = _previous(ctx)
    again = Renders(monkeypatch)
    outcome = _formats.formats(ctx)
    assert again.calls == []
    assert outcome.summary == "0 rendered, 5 unchanged since the last assembly, 0 failed"
    assert ctx.chapters["ch-cost"]["docx"] == "formats/ch-cost.docx"


def test_a_changed_chapter_is_rendered_again_and_the_others_are_not(ctx, signed_book, monkeypatch):
    Renders(monkeypatch)
    _formats.formats(ctx)
    ctx.previous = _previous(ctx)
    with book_kit.draft(signed_book, "ch-cost").open("a", encoding="utf-8") as handle:
        handle.write("A new sentence.\n")
    ctx.chapters["ch-cost"]["inputs"] = _formats.inputs_digest(
        book_kit.draft(signed_book, "ch-cost")
    )
    again = Renders(monkeypatch)
    outcome = _formats.formats(ctx)
    assert again.calls == [("ch-cost", "md"), ("ch-cost", "docx")]
    assert outcome.summary == "1 rendered, 4 unchanged since the last assembly, 0 failed"


def test_a_chapter_whose_file_was_deleted_is_rendered_again(ctx, monkeypatch):
    Renders(monkeypatch)
    _formats.formats(ctx)
    ctx.previous = _previous(ctx)
    (ctx.folder / "formats" / "ch-what.docx").unlink()
    again = Renders(monkeypatch)
    _formats.formats(ctx)
    assert [unit for unit, _ in again.calls] == ["ch-what", "ch-what"]


def test_a_format_that_fails_is_reported_and_the_rest_go_on(ctx, monkeypatch):
    Renders(monkeypatch, refuse={("ch-cost", "docx")})
    outcome = _formats.formats(ctx)
    assert outcome.state == "warn"
    assert outcome.lines == ["ch-cost.docx: pandoc failed: no good"]
    assert outcome.summary == "4 rendered, 0 unchanged since the last assembly, 1 failed"
    cost = ctx.chapters["ch-cost"]
    assert (cost["md"], cost["docx"]) == ("formats/ch-cost.md", None)
    assert ctx.chapters["ch-what"]["docx"] == "formats/ch-what.docx"


def test_the_digest_follows_the_draft_the_mapping_and_the_figures_it_references(signed_book):
    draft = signed_book / "u.md"
    draft.write_text("Text.\n\n<!-- figure: figures/f -->\n", encoding="utf-8")
    base = _formats.inputs_digest(draft)
    assert base == _formats.inputs_digest(draft)
    (signed_book / "figures").mkdir()
    (signed_book / "figures" / "f.tex").write_text("\\draw;", encoding="utf-8")
    with_tex = _formats.inputs_digest(draft)
    (signed_book / "figures" / "f.txt").write_text("+--+", encoding="utf-8")
    with_both = _formats.inputs_digest(draft)
    draft.write_text("Text.\n\n<!-- figure: figures/f -->\nMore.\n", encoding="utf-8")
    assert len({base, with_tex, with_both, _formats.inputs_digest(draft)}) == 4


def test_a_figure_named_with_its_suffix_is_the_same_figure(signed_book):
    figures = signed_book / "figures"
    figures.mkdir()
    (figures / "f.tex").write_text("\\draw;", encoding="utf-8")
    plain = signed_book / "a.md"
    plain.write_text("<!-- figure: figures/f -->\n", encoding="utf-8")
    suffixed = signed_book / "b.md"
    suffixed.write_text("<!-- figure: figures/f.tex -->\n", encoding="utf-8")
    first, second = _formats.inputs_digest(plain), _formats.inputs_digest(suffixed)
    figures.joinpath("f.tex").write_text("\\draw[red];", encoding="utf-8")
    assert _formats.inputs_digest(plain) != first and _formats.inputs_digest(suffixed) != second


def test_a_math_mapping_changes_the_digest(signed_book, isolated_config):
    draft = signed_book / "m.md"
    draft.write_text("Text.\n", encoding="utf-8")
    before = _formats.inputs_digest(draft)
    mapping = isolated_config.DOSSIERS_DIR / "twins" / "m" / "math.md"
    mapping.parent.mkdir(parents=True)
    mapping.write_text("| x | y |\n", encoding="utf-8")
    assert _formats.inputs_digest(draft) != before


def test_a_cited_sources_ledger_row_changes_the_digest(signed_book, example_ledger):
    draft = signed_book / "c.md"
    draft.write_text("Text [@smith_example_2024].\n", encoding="utf-8")
    before = _formats.inputs_digest(draft)
    assert _formats.inputs_digest(draft) == before
    ledger.upsert_reference(example_ledger, make_reference(title="A Retitled Paper"))
    example_ledger.commit()
    assert _formats.inputs_digest(draft) != before


def test_a_ledger_row_no_draft_cites_leaves_the_digest(signed_book, example_ledger):
    draft = signed_book / "c.md"
    draft.write_text("Text [@smith_example_2024].\n", encoding="utf-8")
    before = _formats.inputs_digest(draft)
    add_citable(example_ledger, "jones_other_2020")
    example_ledger.commit()
    assert _formats.inputs_digest(draft) == before


def test_a_draft_that_cites_nothing_never_opens_the_ledger(signed_book, monkeypatch):
    def refuse():
        raise AssertionError("opened the ledger")

    monkeypatch.setattr(_formats.ledger, "reading", refuse)
    draft = signed_book / "n.md"
    draft.write_text("No citation here.\n", encoding="utf-8")
    assert len(_formats.inputs_digest(draft)) == 16


def test_a_citing_draft_with_no_ledger_still_has_a_digest(
    signed_book, isolated_config, monkeypatch, tmp_path
):
    monkeypatch.setattr(isolated_config, "LEDGER_PATH", tmp_path / "absent.sqlite")
    draft = signed_book / "c.md"
    draft.write_text("Text [@smith_example_2024].\n", encoding="utf-8")
    assert len(_formats.inputs_digest(draft)) == 16


def test_the_bib_and_the_csl_change_the_digest(signed_book, isolated_config, monkeypatch):
    csl = signed_book / "style.csl"
    csl.write_text("<style/>", encoding="utf-8")
    monkeypatch.setattr(isolated_config, "CSL_STYLE_PATH", csl)
    draft = signed_book / "n.md"
    draft.write_text("Text.\n", encoding="utf-8")
    first = _formats.inputs_digest(draft)
    isolated_config.BIB_FILE_PATH.write_text("@misc{a,}\n", encoding="utf-8")
    with_bib = _formats.inputs_digest(draft)
    csl.write_text("<style class='in-text'/>", encoding="utf-8")
    assert len({first, with_bib, _formats.inputs_digest(draft)}) == 3


def test_a_local_image_changes_the_digest(signed_book):
    draft = signed_book / "i.md"
    draft.write_text("![A plot](plot.png) and ![remote](https://example.org/x.png)\n", "utf-8")
    before = _formats.inputs_digest(draft)
    (signed_book / "plot.png").write_bytes(b"\x89PNG one")
    one = _formats.inputs_digest(draft)
    (signed_book / "plot.png").write_bytes(b"\x89PNG two")
    assert len({before, one, _formats.inputs_digest(draft)}) == 3
