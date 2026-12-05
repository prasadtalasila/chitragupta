import pytest

from chitragupta.core.draft import spec, unit
from chitragupta.core.draft.spec._commands import build_spec_sign
from tests.conftest import FRESH_OUTLINE as FRESH
from tests.conftest import make_spec_book

RETROFIT = """# Digital Twins

- solutions: none

## Part I {#part-1}

### Chapter 1 -- Why anyone pays {#ch-01}

#### Chapter 1 -- Why anyone pays {#01-why-anyone-pays}

One chapter, one unit, drafted before this outline existed.
"""


@pytest.fixture
def fresh(fresh_book):
    return fresh_book


@pytest.fixture
def retrofit(isolated_config):
    return make_spec_book(isolated_config, RETROFIT)


def test_a_section_described_chapter_is_the_acceptance_unit(fresh):
    ids = [entry["id"] for entry in unit.acceptance_units(fresh)]
    assert ids == ["ch-what"]


def test_a_retrofitted_chapter_leaves_its_section_as_the_unit(retrofit):
    ids = [entry["id"] for entry in unit.acceptance_units(retrofit)]
    assert ids == ["01-why-anyone-pays"]


def test_the_structural_units_are_unchanged_by_any_of_this(fresh):
    assert [entry["id"] for entry in unit.sections(fresh)] == ["sec-model", "sec-data"]


def test_a_contract_can_be_built_for_a_chapter(fresh):
    built = unit.contract(fresh, "ch-what", [])
    assert built["title"] == "What a twin is"
    assert built["draft"].endswith("twins/ch-what.md")
    assert built["ancestors"] == ["part-1"]


def test_a_structural_section_is_refused_by_name(fresh):
    with pytest.raises(unit.UnitError, match="not a unit"):
        unit.contract(fresh, "sec-model", [])


def test_a_part_is_still_refused(fresh):
    with pytest.raises(unit.UnitError, match="not a unit"):
        unit.contract(fresh, "part-1", [])


def test_a_chapter_reads_its_own_sign_off_not_its_parts(fresh):
    build_spec_sign(str(fresh))
    assert unit.contract(fresh, "ch-what", [])["signed_off"] is True


def test_a_retrofitted_section_still_reads_its_chapters_sign_off(retrofit):
    build_spec_sign(str(retrofit))
    assert unit.contract(retrofit, "01-why-anyone-pays", [])["signed_off"] is True


def test_editing_one_chapter_does_not_unsign_another(isolated_config):
    book = make_spec_book(
        isolated_config,
        FRESH.replace(
            "#### The data half {#sec-data}\n\nEstablish the link.\n",
            "#### The data half {#sec-data}\n\nEstablish the link.\n\n"
            "### What a twin costs {#ch-cost}\n\n#### The bill {#sec-bill}\n\nWho pays.\n",
        ),
    )
    build_spec_sign(str(book))
    spec.spec_path(book).write_text(
        spec.spec_path(book).read_text(encoding="utf-8").replace("Who pays.", "Who pays, exactly."),
        encoding="utf-8",
    )
    assert unit.contract(book, "ch-cost", [])["signed_off"] is False
    assert unit.contract(book, "ch-what", [])["signed_off"] is True
