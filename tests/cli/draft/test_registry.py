import pytest

from chitragupta.cli.draft import registry as registry_cli
from chitragupta.core.draft import registry
from tests.conftest import MODEL_GLOSSARY, MODEL_UNIT, REGISTRY_SPEC
from tests.conftest import accept_unit as accept


BOOK_SPEC = REGISTRY_SPEC


@pytest.fixture
def book(signed_book):
    return signed_book


def test_build_writes_one_file_per_registry(book, capsys):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    capsys.readouterr()
    assert registry_cli.main(["build", str(book)]) == 0
    written = registry.registry_dir(book)
    assert (written / "terms.md").is_file()
    assert (written / "claims.md").is_file()
    assert (written / "xrefs.md").is_file()
    assert "digital twin" in (written / "terms.md").read_text(encoding="utf-8")
    assert "1 of 2" in capsys.readouterr().out


def test_building_twice_over_unchanged_units_writes_the_same_bytes(book):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    registry_cli.main(["build", str(book)])
    first = (registry.registry_dir(book) / "terms.md").read_text(encoding="utf-8")
    registry_cli.main(["build", str(book)])
    assert (registry.registry_dir(book) / "terms.md").read_text(encoding="utf-8") == first


def test_check_reports_findings_and_still_exits_zero(book, capsys):
    accept(book, "ch-model", "See [nothing](#sec-nowhere).\n")
    capsys.readouterr()
    assert registry_cli.main(["check", str(book)]) == 0
    out = capsys.readouterr().out
    assert "sec-nowhere" in out
    assert "not a verdict" in out


def test_check_says_how_many_units_it_could_not_see(book, capsys):
    accept(book, "ch-model", MODEL_UNIT)
    (book / "ch-data.md").write_text("Unaccepted.\n", encoding="utf-8")
    capsys.readouterr()
    registry_cli.main(["check", str(book)])
    assert "ch-data" in capsys.readouterr().out


def test_check_on_a_clean_book_says_so(book, capsys):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    accept(book, "ch-data", "The other half.\n", glossary="- **link** -- the live data feed")
    capsys.readouterr()
    assert registry_cli.main(["check", str(book)]) == 0
    assert "no findings" in capsys.readouterr().out


def test_an_excerpt_is_what_a_later_unit_should_be_given(book, capsys):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    capsys.readouterr()
    assert registry_cli.main(["excerpt", str(book), "ch-data"]) == 0
    out = capsys.readouterr().out
    assert "digital twin" in out
    assert "ch-model" in out


def test_an_excerpt_carries_the_other_units_symbols(book, capsys):
    accept(
        book,
        "ch-model",
        MODEL_UNIT,
        glossary="- **Baseline** -- the present value",
        math={"M_0": "M_0"},
        symbols=[("M_0", "**Baseline**")],
    )
    capsys.readouterr()
    registry_cli.main(["excerpt", str(book), "ch-data"])
    out = capsys.readouterr().out
    assert "- **Baseline** (in ch-model) -- the present value" in out
    assert "- `M_0` (in ch-model) -- **Baseline**" in out


def test_an_excerpt_leaves_out_the_units_own_definitions(book, capsys):
    accept(book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
    capsys.readouterr()
    registry_cli.main(["excerpt", str(book), "ch-model"])
    assert "digital twin" not in capsys.readouterr().out


def test_an_excerpt_carries_an_in_prose_label_no_xref_has_reached_yet(book, capsys):
    accept(book, "ch-model", "A figure of the model {#fig-model}\n")
    capsys.readouterr()
    assert registry_cli.main(["excerpt", str(book), "ch-data"]) == 0
    assert "fig-model" in capsys.readouterr().out


def test_a_book_with_no_outline_is_refused_by_name(isolated_config, capsys):
    assert registry_cli.main(["build", str(isolated_config.DRAFTS_DIR / "unplanned")]) == 1
    assert "spec init" in capsys.readouterr().err


def test_the_verb_is_reachable_through_the_drafting_layers_front_door(book, capsys):
    from chitragupta.cli import draft

    accept(book, "ch-model", MODEL_UNIT)
    capsys.readouterr()
    assert draft.main(["registry", "check", str(book)]) == 0
    assert "not a verdict" in capsys.readouterr().out


def test_no_subcommand_is_a_malformed_invocation():
    with pytest.raises(SystemExit) as exit_info:
        registry_cli.main([])
    assert exit_info.value.code == 2
