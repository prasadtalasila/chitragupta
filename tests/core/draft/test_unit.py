import pytest

from chitragupta.core.draft import spec, unit
from tests.kits.book import UNIT_SPEC, write_unit_draft


BOOK_SPEC = GOOD_SPEC = UNIT_SPEC


def test_a_contract_carries_the_spec_slice_and_the_sources(book):
    contract = unit.contract(book, "ch-model", ["smith_example_2024"])
    assert contract["title"] == "The model half"
    assert contract["ancestors"] == ["part-foundations"]
    assert contract["brief"].startswith("Establish that a twin")
    assert contract["sources"] == ["smith_example_2024"]
    assert contract["draft"].endswith("twins/ch-model.md")


def test_only_a_section_is_a_generation_unit(book):
    with pytest.raises(unit.UnitError, match="not a unit"):
        unit.contract(book, "part-foundations", [])


def test_an_unknown_unit_is_refused_by_name(book):
    with pytest.raises(unit.UnitError, match="sec-nope"):
        unit.contract(book, "sec-nope", [])


def test_a_spec_that_does_not_parse_is_refused(book):
    spec.spec_path(book).write_text("# Book\n\n## Part I\n", encoding="utf-8")
    with pytest.raises(unit.UnitError, match="does not parse"):
        unit.contract(book, "ch-model", [])


def test_a_book_with_no_outline_at_all_is_refused_by_name(isolated_config):
    with pytest.raises(unit.UnitError, match="spec init"):
        unit.contract(isolated_config.DRAFTS_DIR / "unplanned", "ch-model", [])


def test_the_input_digest_changes_when_the_brief_changes(book):
    before = unit.input_digest(unit.contract(book, "ch-model", []))
    spec.spec_path(book).write_text(
        GOOD_SPEC.replace("a live data link", "a live data link, and nothing else"),
        encoding="utf-8",
    )
    assert unit.input_digest(unit.contract(book, "ch-model", [])) != before


def test_the_input_digest_changes_when_the_sources_change(book):
    contract = unit.contract(book, "ch-model", [])
    with_source = unit.contract(book, "ch-model", ["smith_example_2024"])
    assert unit.input_digest(contract) != unit.input_digest(with_source)


def test_the_input_digest_ignores_the_order_sources_were_given_in(book):
    first = unit.contract(book, "ch-model", ["b_2020", "a_2019"])
    second = unit.contract(book, "ch-model", ["a_2019", "b_2020"])
    assert unit.input_digest(first) == unit.input_digest(second)


def test_a_units_own_prose_is_not_part_of_its_input_digest(book):
    before = unit.input_digest(unit.contract(book, "ch-model", []))
    write_unit_draft(book, "ch-model")
    assert unit.input_digest(unit.contract(book, "ch-model", [])) == before


def test_a_tex_unit_is_found_where_a_md_one_would_be(book):
    (book).mkdir(parents=True, exist_ok=True)
    (book / "ch-model.tex").write_text("A fragment.\n", encoding="utf-8")
    assert unit.contract(book, "ch-model", [])["draft"].endswith(".tex")


ESCAPING_IDS = ["../../x", "a/../../b"]


@pytest.mark.parametrize("escaping", ESCAPING_IDS)
def test_record_path_refuses_an_id_that_leaves_the_units_directory(book, escaping):
    with pytest.raises(unit.UnitError, match="outside"):
        unit.record_path(book, escaping)


@pytest.mark.parametrize("escaping", ESCAPING_IDS)
def test_draft_path_refuses_an_id_that_leaves_the_book(book, escaping):
    with pytest.raises(unit.UnitError, match="outside"):
        unit.draft_path(book, escaping)


def test_an_absolute_id_discards_the_book_entirely_and_is_refused(book, tmp_path):
    absolute = str(tmp_path / "evil")
    with pytest.raises(unit.UnitError, match="outside"):
        unit.record_path(book, absolute)
    with pytest.raises(unit.UnitError, match="outside"):
        unit.draft_path(book, absolute)


def test_a_units_directory_symlinked_out_of_the_spec_tree_is_refused(book, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    units = spec.spec_dir(book) / unit.UNITS_DIRNAME
    units.parent.mkdir(parents=True, exist_ok=True)
    units.symlink_to(outside, target_is_directory=True)
    with pytest.raises(unit.UnitError, match="outside"):
        unit.record_path(book, "ch-model")
