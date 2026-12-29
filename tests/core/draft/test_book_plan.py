import pytest

from chitragupta.core.draft.book._plan import read_plan
from chitragupta.core.draft.spec import SpecError
from tests.core.draft import book_kit
from tests.kits.book import make_spec_book


@pytest.fixture
def book(isolated_config):
    return make_spec_book(isolated_config, book_kit.OUTLINE)


def test_the_plan_lists_the_parts_in_outline_order_with_their_entries(book):
    plan = read_plan(book)
    assert plan.title == "Composable Twins" and plan.author == "Prasad Talasila"
    assert [(part.id, part.matter) for part in plan.parts] == [
        ("front", "front"),
        ("part-i", None),
        ("appendices", "appendices"),
        ("back", "back"),
    ]
    assert [entry.id for entry in plan.parts[1].entries] == ["ch-cost", "ch-what", "ch-one"]


def test_the_unit_of_a_chapter_is_the_chapter_unless_its_one_section_says_nothing_more(book):
    plan = read_plan(book)
    assert [(entry.id, entry.unit) for entry in plan.units] == [
        ("preface", "preface"),
        ("ch-cost", "ch-cost"),
        ("ch-what", "ch-what"),
        ("ch-one", "sec-one"),
        ("app-install", "app-install"),
    ]
    what = next(entry for entry in plan.units if entry.id == "ch-what")
    assert what.sections == (("sec-model", "The model half"), ("sec-data", "The data half"))


def test_a_generated_page_has_no_unit_and_matter_decides_what_is_indexed(book):
    plan = read_plan(book)
    pages = {entry.id: entry for entry in plan.parts[3].entries}
    assert pages["glossary"].generated and pages["glossary"].unit is None
    by_id = {entry.id: entry for entry in plan.units}
    assert [by_id[name].indexed for name in ("preface", "ch-cost", "app-install")] == [
        False,
        True,
        True,
    ]


def test_the_plan_knows_whether_the_outline_has_an_index_or_a_solutions_page(book):
    assert read_plan(book).has_index and not read_plan(book).has_solutions_page


def test_the_digest_is_the_outlines_own(book):
    from chitragupta.core.draft import spec

    assert read_plan(book).outline_digest == spec.digest(spec.spec_path(book).read_text("utf-8"))


def test_a_book_without_an_outline_is_refused(isolated_config):
    with pytest.raises(SpecError):
        read_plan(isolated_config.DRAFTS_DIR / "nothing")


def test_a_solutions_page_in_the_back_matter_is_noticed(isolated_config):
    text = book_kit.OUTLINE.replace("- solutions: none\n", "").replace(
        "### Index {#index}", "### Solutions {#solutions}\n\n### Index {#index}"
    )
    plan = read_plan(make_spec_book(isolated_config, text))
    assert plan.has_solutions_page and plan.solutions == "back-matter"
