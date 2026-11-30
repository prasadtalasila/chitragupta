import pytest

from chitragupta.cli.draft import registry as registry_cli
from chitragupta.core.draft import registry
from tests.conftest import MODEL_UNIT
from tests.conftest import REGISTRY_SPEC as BOOK_SPEC  # noqa: F401
from tests.conftest import accept_unit as accept


@pytest.fixture
def book(signed_book):
    return signed_book


@pytest.fixture
def no_pandoc_needed(monkeypatch):
    monkeypatch.setattr(
        "chitragupta.core.draft.registry._commands.markdown_to_latex", lambda texts: list(texts)
    )


def test_the_symbols_registry_is_written(book, capsys):
    accept(
        book,
        "ch-model",
        MODEL_UNIT,
        glossary="",
        math={"m_lo": "m_lo"},
        symbols=[("m_lo", "**Moisture thresholds**, lower")],
    )
    registry_cli.main(["build", str(book)])
    text = (registry.registry_dir(book) / "symbols.md").read_text(encoding="utf-8")
    assert "| m_lo | **Moisture thresholds**, lower | ch-model |" in text


def test_an_excerpt_leaves_out_a_row_that_settled_nothing(book, capsys):
    accept(
        book, "ch-model", MODEL_UNIT, glossary="", math={"k": "k"}, symbols=[("k", "**Nothing**")]
    )
    capsys.readouterr()
    registry_cli.main(["excerpt", str(book), "ch-data"])
    assert "`k`" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "symbols, refused",
    [
        ([("k", "**Nothing**")], True),
        ([("k", "see ch-data")], True),
        ([("k", "gain"), ("x", "state")], True),  # `x` is unmapped
        ([("k", "gain"), ("k", "rate")], True),  # malformed: two rows
        ([], False),  # a missing meaning is reported, never refused
    ],
)
def test_build_refuses_what_would_print_wrong(
    book, tmp_path, no_pandoc_needed, capsys, symbols, refused
):
    accept(
        book,
        "ch-model",
        MODEL_UNIT,
        glossary="- **Model** -- a model.",
        math={"k": "k"},
        symbols=symbols,
    )
    code = registry_cli.main(["build", str(book), "--notation", str(tmp_path / "n.tex")])
    assert code == (1 if refused else 0)
    if refused:
        assert "no page written" in capsys.readouterr().err
