import pytest

from chitragupta.core.draft import registry
from chitragupta.core.draft.registry import _pages
from chitragupta.core.draft.render_output import _markdown_to_latex
from chitragupta.core.draft.render_output._errors import ConversionError, MissingBinary
from tests.conftest import pandoc_available

from tests.core.draft.test_registry import BOOK_SPEC, accept  # noqa: F401


@pytest.fixture
def book(signed_book):
    return signed_book


def identity(texts):
    return list(texts)


def pages(book):
    return _pages.render(registry.build(book), identity)


def test_terms_are_alphabetical_whatever_order_the_units_hold_them(book):
    accept(
        book, "ch-model", "", glossary="- **Model** -- a description.\n- **Baseline** -- a value."
    )
    glossary, _ = pages(book)
    assert glossary.index("Baseline") < glossary.index("Model")


def test_one_definition_prints_inline_with_its_chapter(book):
    accept(book, "ch-model", "", glossary="- **Model** -- a description.")
    glossary, _ = pages(book)
    assert "\\item[{Model}] a description. (\\Cref{ch-model})" in glossary
    assert "\\chapter*{Glossary}" in glossary
    assert "\\addcontentsline{toc}{chapter}{Glossary}" in glossary
    assert "\\markboth{\\MakeUppercase{Glossary}}{\\MakeUppercase{Glossary}}" in glossary


def test_several_definitions_print_numbered_in_outline_order(book):
    accept(book, "ch-data", "", glossary="- **Digital twin (DT)** -- a DO paired with a PT.")
    accept(book, "ch-model", "", glossary="- **Digital twin** -- software that keeps a model.")
    glossary, _ = pages(book)
    first = glossary.index("software that keeps a model. (\\Cref{ch-model})")
    second = glossary.index("a DO paired with a PT. (\\Cref{ch-data})")
    assert "\\begin{enumerate}" in glossary
    assert first < second
    assert "\\item[{Digital twin}]" in glossary


def test_an_identical_definition_prints_once_with_every_chapter(book):
    accept(book, "ch-model", "", glossary="- **Sensor** -- a component.")
    accept(book, "ch-data", "", glossary="- **Sensor** -- a component.")
    glossary, _ = pages(book)
    assert "\\item[{Sensor}] a component. (\\Cref{ch-model}, \\Cref{ch-data})" in glossary
    assert "enumerate" not in glossary


def test_a_terms_symbol_is_shown_after_its_name(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Baseline** -- a value.",
        math={"M_0": "M_0"},
        symbols=[("M_0", "**Baseline**")],
    )
    glossary, _ = pages(book)
    assert "\\item[{Baseline ($M_0$)}]" in glossary


def test_a_symbol_in_words_is_in_the_list_of_symbols_and_not_the_glossary(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="",
        math={"x_k": "x_k"},
        symbols=[("x_k", "the state at step k")],
    )
    glossary, notation = pages(book)
    assert glossary is None
    assert "$x_k$ & the state at step k & \\Cref{ch-model} \\\\" in notation


def test_no_terms_means_no_pages(book):
    accept(book, "ch-model", "", glossary="")
    assert pages(book) == (None, None)


def test_several_symbols_of_one_term_share_its_heading(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Moisture thresholds** -- the two readings.",
        math={"m_lo": "m_\\mathrm{lo}", "m_hi": "m_\\mathrm{hi}"},
        symbols=[
            ("m_lo", "**Moisture thresholds**, lower"),
            ("m_hi", "**Moisture thresholds**, upper"),
        ],
    )
    glossary, notation = pages(book)
    assert "\\item[{Moisture thresholds ($m_\\mathrm{lo}$, $m_\\mathrm{hi}$)}]" in glossary
    assert "$m_\\mathrm{lo}$ & Moisture thresholds, lower & \\Cref{ch-model}" in notation
    assert "$m_\\mathrm{hi}$ & Moisture thresholds, upper & \\Cref{ch-model}" in notation


def test_each_definition_carries_its_own_units_symbols(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Residual** -- a signal over time.",
        math={"r(t)": "r(t)"},
        symbols=[("r(t)", "**Residual**")],
    )
    accept(
        book,
        "ch-data",
        "",
        glossary="- **Residual** -- a sampled value.",
        math={"r": "r"},
        symbols=[("r", "**Residual**")],
    )
    glossary, notation = pages(book)
    assert "\\item[{Residual}]" in glossary
    assert "\\item ($r(t)$) a signal over time. (\\Cref{ch-model})" in glossary
    assert "\\item ($r$) a sampled value. (\\Cref{ch-data})" in glossary
    assert "$r(t)$ & Residual & \\Cref{ch-model} \\\\" in notation
    assert "$r$ & Residual & \\Cref{ch-data} \\\\" in notation


def test_a_unit_linking_a_term_it_does_not_define_adds_only_a_chapter(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Residual** -- the difference.",
        math={"r": "r"},
        symbols=[("r", "**Residual**")],
    )
    accept(book, "ch-data", "", glossary="", math={"r": "r"}, symbols=[("r", "**Residual**")])
    glossary, notation = pages(book)
    assert "\\item[{Residual ($r$)}] the difference. (\\Cref{ch-model})" in glossary
    assert "$r$ & Residual & \\Cref{ch-model}, \\Cref{ch-data} \\\\" in notation


def test_a_row_is_typeset_as_its_defining_unit_sets_it_not_a_pointer(book):
    accept(book, "ch-model", "", glossary="", math={"k": "k_a"}, symbols=[("k", "see ch-data")])
    accept(book, "ch-data", "", glossary="", math={"k": "k_b"}, symbols=[("k", "gain")])
    _, notation = pages(book)
    assert "$k_b$ & gain & \\Cref{ch-model}, \\Cref{ch-data} \\\\" in notation


def test_two_keys_set_alike_for_one_term_print_one_symbol(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Sampling interval** -- how often a quantity is read.",
        math={"Ts": "T_s", "T_s": "T_s"},
        symbols=[("Ts", "**Sampling interval**"), ("T_s", "**Sampling interval**")],
    )
    glossary, _ = pages(book)
    assert "\\item[{Sampling interval ($T_s$)}]" in glossary


def test_a_term_no_row_links_to_prints_without_a_symbol(book):
    accept(book, "ch-model", "", glossary="- **Electrical conductivity (EC)** -- of the soil.")
    glossary, notation = pages(book)
    assert "\\item[{Electrical conductivity (EC)}] of the soil." in glossary
    assert notation is None


def test_a_symbol_with_one_meaning_is_one_row_as_check_says(book):
    accept(book, "ch-model", "", glossary="", math={"k": "k"}, symbols=[("k", "The gain")])
    accept(book, "ch-data", "", glossary="", math={"k": "k"}, symbols=[("k", "the gain")])
    _, notation = pages(book)
    assert notation.count("$k$ &") == 1
    findings = registry.findings(registry.build(book))
    assert not [text for kind, text in findings if kind == "notation"]


def test_one_meaning_in_several_chapters_is_one_row(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Real-time factor** -- a ratio.",
        math={"RTF": "RTF"},
        symbols=[("RTF", "**Real-time factor**")],
    )
    accept(book, "ch-data", "", glossary="", math={"RTF": "RTF"}, symbols=[("RTF", "see ch-model")])
    _, notation = pages(book)
    assert notation.count("$RTF$ &") == 1
    assert "$RTF$ & Real-time factor & \\Cref{ch-model}, \\Cref{ch-data} \\\\" in notation
    assert "\\chapter*{List of Symbols}" in notation
    assert (
        "\\markboth{\\MakeUppercase{List of Symbols}}{\\MakeUppercase{List of Symbols}}" in notation
    )


def test_different_meanings_are_one_row_each(book):
    accept(book, "ch-model", "", glossary="", math={"k": "k"}, symbols=[("k", "gain")])
    accept(book, "ch-data", "", glossary="", math={"k": "k"}, symbols=[("k", "rate constant")])
    _, notation = pages(book)
    assert "$k$ & gain & \\Cref{ch-model}" in notation
    assert "$k$ & rate constant & \\Cref{ch-data}" in notation


def test_greek_follows_latin_and_anything_else_comes_last(book):
    names = ("theta", "V", "2n", "mu_k", "t")
    accept(
        book,
        "ch-model",
        "",
        glossary="",
        math={name: name for name in names},
        symbols=[(name, "q") for name in names],
    )
    _, notation = pages(book)
    order = [notation.index(f"${s}$ &") for s in ("t", "V", "mu_k", "theta", "2n")]
    assert order == sorted(order)


def test_a_mapped_symbol_is_typeset_with_its_units_math(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Baseline** -- above `M_0` here.",
        math={"M_0": "M_{0}"},
        symbols=[("M_0", "**Baseline**")],
    )
    glossary, notation = pages(book)
    assert "$M_{0}$ & Baseline" in notation
    assert "\\item[{Baseline ($M_{0}$)}] above $M_{0}$ here." in glossary


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_the_real_conversion_escapes_and_typesets(book):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Share** -- 50% of **all** runs & more.",
        math={"p": "p"},
        symbols=[("p", "**Share**")],
    )
    glossary, notation = _pages.render(registry.build(book), _markdown_to_latex.markdown_to_latex)
    assert "50\\% of \\textbf{all} runs \\& more." in glossary
    assert "\\(p\\) & Share" in notation


def build(book, tmp_path, *extra):
    glossary, notation = tmp_path / "glossary.tex", tmp_path / "notation.tex"
    args = ["build", str(book), "--glossary", str(glossary), "--notation", str(notation)]
    return registry.main(args + list(extra)), glossary, notation


@pytest.fixture
def no_pandoc_needed(monkeypatch):
    monkeypatch.setattr("chitragupta.core.draft.registry._cli.markdown_to_latex", identity)


def test_build_writes_both_pages(book, tmp_path, no_pandoc_needed, capsys):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Baseline** -- a value.",
        math={"M_0": "M_0"},
        symbols=[("M_0", "**Baseline**")],
    )
    code, glossary, notation = build(book, tmp_path)
    assert code == 0
    assert "Baseline" in glossary.read_text(encoding="utf-8")
    assert "$M_0$" in notation.read_text(encoding="utf-8")
    assert f"Wrote {glossary}." in capsys.readouterr().out


def test_rebuilding_unchanged_units_writes_the_same_bytes(book, tmp_path, no_pandoc_needed):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Baseline** -- a value.",
        math={"M_0": "M_0"},
        symbols=[("M_0", "**Baseline**")],
    )
    _, glossary, notation = build(book, tmp_path)
    first = glossary.read_bytes(), notation.read_bytes()
    build(book, tmp_path)
    assert (glossary.read_bytes(), notation.read_bytes()) == first


def test_an_off_format_bullet_refuses_and_leaves_an_earlier_page_alone(
    book, tmp_path, no_pandoc_needed, capsys
):
    accept(book, "ch-model", "", glossary="- **Model** -- a description.")
    _, glossary, notation = build(book, tmp_path)
    before = glossary.read_text(encoding="utf-8")
    accept(book, "ch-model", "Edited.\n", glossary="- **Residual**: the difference.")
    code, _, _ = build(book, tmp_path)
    err = capsys.readouterr().err
    assert code == 1
    assert "[glossary] ch-model scope.md:" in err and "no page written" in err
    assert glossary.read_text(encoding="utf-8") == before
    assert (registry.registry_dir(book) / "terms.md").is_file()


def test_nothing_to_print_writes_no_page_and_says_so(book, tmp_path, no_pandoc_needed, capsys):
    accept(book, "ch-model", "", glossary="- **Model** -- a description.")
    code, glossary, notation = build(book, tmp_path)
    assert code == 0
    assert glossary.is_file() and not notation.exists()
    assert "No symbol entries" in capsys.readouterr().out


def test_only_the_page_asked_for_is_written(book, tmp_path, no_pandoc_needed):
    accept(
        book,
        "ch-model",
        "",
        glossary="- **Baseline** -- a value.",
        math={"M_0": "M_0"},
        symbols=[("M_0", "**Baseline**")],
    )
    glossary = tmp_path / "glossary.tex"
    assert registry.main(["build", str(book), "--glossary", str(glossary)]) == 0
    assert glossary.is_file() and not (tmp_path / "notation.tex").exists()


def test_a_missing_pandoc_refuses_with_the_render_layers_error(book, tmp_path, monkeypatch, capsys):
    def missing(texts):
        raise MissingBinary("'pandoc' is not on PATH.")

    monkeypatch.setattr("chitragupta.core.draft.registry._cli.markdown_to_latex", missing)
    accept(book, "ch-model", "", glossary="- **Model** -- a description.")
    code, glossary, _ = build(book, tmp_path)
    assert code == 1
    assert "[missing-binary]" in capsys.readouterr().err
    assert not glossary.exists()


@pytest.mark.parametrize(
    "error", [ConversionError("a text holds the separator"), OSError("pandoc")]
)
def test_a_failed_conversion_refuses_without_a_traceback(
    book, tmp_path, monkeypatch, capsys, error
):
    def failing(texts):
        raise error

    monkeypatch.setattr("chitragupta.core.draft.registry._cli.markdown_to_latex", failing)
    accept(book, "ch-model", "", glossary="- **Model** -- a description.")
    code, glossary, _ = build(book, tmp_path)
    assert code == 1
    assert "[conversion]" in capsys.readouterr().err
    assert not glossary.exists()


def test_check_still_exits_zero_on_the_bullets_build_refuses(book, capsys):
    accept(book, "ch-model", "", glossary="- **Residual**: the difference.")
    capsys.readouterr()
    assert registry.main(["check", str(book)]) == 0
    assert "[glossary]" in capsys.readouterr().out


def test_a_refused_page_leaves_no_temporary_file(book, tmp_path, monkeypatch):
    def failing_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(_pages.os, "replace", failing_replace)
    with pytest.raises(OSError):
        _pages.write(tmp_path / "rendered" / "glossary.tex", "text")
    assert list((tmp_path / "rendered").iterdir()) == []
