import pytest

from chitragupta.core.draft import spec, unit


@pytest.fixture
def book(matter_book):
    return matter_book


def test_a_chapter_with_no_sections_is_its_own_unit(book):
    ids = [entry["id"] for entry in unit.acceptance_units(book)]
    assert ids == ["preface", "ch-cost", "ch-what", "app-install"]


def test_no_generated_page_is_a_unit(book):
    ids = {entry["id"] for entry in unit.acceptance_units(book)}
    assert ids.isdisjoint(spec.GENERATED)
