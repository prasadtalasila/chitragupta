import pytest

from chitragupta.cli.draft import registry as registry_cli
from chitragupta.core.draft import registry
from chitragupta.core.draft.render_output._errors import ConversionError, MissingBinary
from tests.kits.book import accept_unit as accept
from tests.kits.book import REGISTRY_SPEC as BOOK_SPEC  # noqa: F401


@pytest.fixture
def book(signed_book):
    return signed_book


def build(book, tmp_path, *extra):
    glossary, notation = tmp_path / "glossary.tex", tmp_path / "notation.tex"
    args = ["build", str(book), "--glossary", str(glossary), "--notation", str(notation)]
    return registry_cli.main(args + list(extra)), glossary, notation


@pytest.fixture
def no_pandoc_needed(monkeypatch):
    monkeypatch.setattr(
        "chitragupta.core.draft.registry._commands.markdown_to_latex", lambda texts: list(texts)
    )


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
    assert registry_cli.main(["build", str(book), "--glossary", str(glossary)]) == 0
    assert glossary.is_file() and not (tmp_path / "notation.tex").exists()


def test_a_missing_pandoc_refuses_with_the_render_layers_error(book, tmp_path, monkeypatch, capsys):
    def missing(texts):
        raise MissingBinary("'pandoc' is not on PATH.")

    monkeypatch.setattr("chitragupta.core.draft.registry._commands.markdown_to_latex", missing)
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

    monkeypatch.setattr("chitragupta.core.draft.registry._commands.markdown_to_latex", failing)
    accept(book, "ch-model", "", glossary="- **Model** -- a description.")
    code, glossary, _ = build(book, tmp_path)
    assert code == 1
    assert "[conversion]" in capsys.readouterr().err
    assert not glossary.exists()


def test_check_still_exits_zero_on_the_bullets_build_refuses(book, capsys):
    accept(book, "ch-model", "", glossary="- **Residual**: the difference.")
    capsys.readouterr()
    assert registry_cli.main(["check", str(book)]) == 0
    assert "[glossary]" in capsys.readouterr().out
