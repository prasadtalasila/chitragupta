import pytest

from chitragupta.core.draft.book._markdown import book_markdown
from chitragupta.core.draft.book._plan import read_plan
from tests.core.draft import book_kit
from tests.kits.book import make_spec_book


@pytest.fixture
def plan(isolated_config):
    return read_plan(make_spec_book(isolated_config, book_kit.OUTLINE))


def test_parts_are_headings_and_a_single_unit_chapter_is_one_link(plan):
    text = book_markdown(plan, "A. Author", set())
    assert text.startswith("# Composable Twins\n\nA. Author\n\n## Front matter\n\n")
    assert "- [Preface](preface.tex)" in text
    assert "- [What a twin costs](ch-cost.tex)" in text
    assert "- [One chapter, one section](sec-one.tex)" in text


def test_a_chapter_with_several_sections_is_a_heading_and_a_list_of_its_sections(plan):
    text = book_markdown(plan, "A. Author", set())
    assert (
        "### What a twin is\n\n"
        "- [The model half](ch-what.tex#sec-model)\n"
        "- [The data half](ch-what.tex#sec-data)\n"
    ) in text


def test_a_generated_page_is_listed_only_when_it_was_written(plan):
    assert "Glossary" not in book_markdown(plan, "A. Author", set())
    text = book_markdown(plan, "A. Author", {"glossary", "symbols"})
    assert "- [Glossary](glossary.tex)" in text and "- [List of Symbols](notation.tex)" in text
    assert "List of Figures" not in text and "Index" not in text


def test_the_file_ends_in_one_newline(plan):
    text = book_markdown(plan, "A. Author", set())
    assert text.endswith("\n") and not text.endswith("\n\n")
