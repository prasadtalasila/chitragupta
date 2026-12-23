import pytest

from chitragupta.core.draft import spec
from chitragupta.core.draft.book import _compose
from chitragupta.core.envelope import version
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


@pytest.fixture
def ctx(signed_book):
    ctx = book_kit.context(signed_book)
    for unit in book_kit.UNITS:
        path = ctx.folder / f"{unit}.tex"
        path.write_text(f"\\chapter{{{unit}}}\n", encoding="utf-8")
        ctx.fragments[unit] = path
    return ctx


def _text(ctx):
    return (ctx.folder / "book.tex").read_text(encoding="utf-8")


def test_book_tex_and_book_md_are_composed_from_the_outline(ctx):
    outcome = _compose.compose(ctx)
    assert (outcome.state, outcome.summary) == ("ok", "10 outline entries placed under 4 parts")
    text = _text(ctx)
    assert "\\newcommand{\\BookAuthor}{A. Author}" in text
    assert f"outline {ctx.plan.outline_digest}" in text and f"chitragupta {version()}" in text
    assert (ctx.folder / "book.md").read_text(encoding="utf-8").startswith("# Composable Twins\n")


def test_an_author_given_for_this_build_is_the_one_printed_and_the_outline_is_untouched(ctx):
    before = spec.spec_path(ctx.book).read_text(encoding="utf-8")
    ctx.author = "Someone Else"
    _compose.compose(ctx)
    assert "\\newcommand{\\BookAuthor}{Someone Else}" in _text(ctx)
    assert spec.spec_path(ctx.book).read_text(encoding="utf-8") == before


def test_an_authored_preamble_and_copyright_page_are_copied_beside_the_book_and_input(ctx):
    folder = spec.spec_dir(ctx.book)
    (folder / "preamble.tex").write_text("\\setcounter{secnumdepth}{-2}\n", encoding="utf-8")
    (folder / "copyright.tex").write_text("Copyright.\n", encoding="utf-8")
    _compose.compose(ctx)
    text = _text(ctx)
    assert "\\input{preamble}" in text and "\\input{copyright}" in text
    assert (ctx.folder / "preamble.tex").read_text(encoding="utf-8").startswith("\\setcounter")
    assert (ctx.folder / "copyright.tex").is_file()


def test_a_book_with_neither_writes_no_input_for_them(ctx):
    _compose.compose(ctx)
    assert "\\input{preamble}" not in _text(ctx) and "\\input{copyright}" not in _text(ctx)
    assert not (ctx.folder / "preamble.tex").exists()


def test_a_page_the_registries_wrote_is_printed_where_the_outline_puts_it(ctx):
    for name in ("glossary.tex", "notation.tex"):
        (ctx.folder / name).write_text("\\chapter*{Page}\n", encoding="utf-8")
    _compose.compose(ctx)
    assert "\\input{glossary}\n\\input{notation}" in _text(ctx)
    assert "(glossary.tex)" in (ctx.folder / "book.md").read_text(encoding="utf-8")


def test_the_lists_print_only_when_a_fragment_has_a_captioned_figure_or_table(ctx):
    ctx.fragments["ch-cost"].write_text(
        "\\chapter{c}\n\\begin{figure}\n\\caption{F}\n\\end{figure}\n"
        "\\begin{longtable}[]{@{}l@{}}\n\\caption{T}\\tabularnewline\n\\end{longtable}\n",
        encoding="utf-8",
    )
    _compose.compose(ctx)
    assert "\\listoffigures" in _text(ctx) and "\\listoftables" in _text(ctx)


def test_the_index_is_printed_only_when_its_terms_were_written(ctx):
    ctx.index_terms = True
    _compose.compose(ctx)
    assert "printindex" not in _text(ctx)
    (ctx.folder / "index-terms.json").write_text("{}", encoding="utf-8")
    _compose.compose(ctx)
    assert "\\printindex" in _text(ctx) and "\\usepackage{imakeidx}" in _text(ctx)


def test_what_the_fragments_asked_the_book_to_load_is_loaded(ctx):
    ctx.libraries.update({"fit"})
    ctx.includes.update({"floats", "check", "unicode"})
    _compose.compose(ctx)
    text = _text(ctx)
    for line in (
        "\\usetikzlibrary{fit}",
        "\\input{chitragupta-floats}",
        "\\input{chitragupta-check}",
        "\\input{chitragupta-lualatex}",
    ):
        assert line in text


def test_a_book_whose_files_cite_nothing_has_no_bibliography(ctx):
    _compose.compose(ctx)
    assert "\\bibliography{" not in _text(ctx) and ctx.cites is False


@pytest.mark.parametrize("name", ["copyright.tex", "preamble.tex", "ch-cost.tex"])
def test_one_citation_in_any_file_the_book_inputs_brings_the_bibliography(ctx, name):
    authored = name in ("copyright.tex", "preamble.tex")
    path = (spec.spec_dir(ctx.book) if authored else ctx.folder) / name
    path.write_text("\\chapter{x}\\nocite{smith_example_2024}\n", encoding="utf-8")
    _compose.compose(ctx)
    assert "\\bibliography{bibliography}" in _text(ctx) and ctx.cites is True


def test_a_copy_of_a_copyright_page_since_deleted_brings_no_bibliography(ctx):
    left = ctx.folder / "copyright.tex"
    left.write_text("\\citep{smith_example_2024}\n", encoding="utf-8")
    _compose.compose(ctx)
    assert ctx.cites is False
