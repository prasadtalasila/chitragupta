import pytest

from chitragupta.core.draft.carry import CarryRefused
from chitragupta.core.draft.carry.selection import (
    Span,
    blocks,
    inserted,
    insertion,
    lines_of,
    removed,
    select,
)
from chitragupta.core.refusals import UsageRefused

DRAFT = (
    "# Title\n"
    "\n"
    "## One\n"
    "\n"
    "First para\n"
    "goes on.\n"
    "\n"
    "### One.a\n"
    "\n"
    "Sub para.\n"
    "\n"
    "## Two\n"
    "\n"
    "```\n"
    "# not a heading\n"
    "\n"
    "code\n"
    "```\n"
    "\n"
    "$$\n"
    "\n"
    "x = 1\n"
    "$$\n"
    "\n"
    "| a | b |\n"
    "|---|---|\n"
    "\n"
    ": A caption.\n"
    "<!-- table: t -->\n"
)


def test_blocks_keep_fences_displays_and_table_captions_whole():
    assert blocks(lines_of(DRAFT)) == [
        Span(1, 1),
        Span(3, 3),
        Span(5, 6),
        Span(8, 8),
        Span(10, 10),
        Span(12, 12),
        Span(14, 18),
        Span(20, 23),
        Span(25, 29),
    ]


def test_a_shorter_fence_inside_a_longer_one_does_not_end_the_block():
    text = "````markdown\n```bash\n\necho\n```\n````\n\nafter\n"
    assert blocks(lines_of(text)) == [Span(1, 6), Span(8, 8)]


def test_a_title_that_starts_with_a_hash_names_its_section():
    text = "## #1 priority\n\ntext\n\n## Two\n"
    assert select(text, "d.md", "#1 priority", None).span == Span(1, 4)
    assert select(text, "d.md", "## #1 priority", None).span == Span(1, 4)


@pytest.mark.parametrize("named", ["One", "One {#sec-one}", "## One"])
def test_a_heading_with_an_attribute_is_named_with_or_without_it(named):
    text = "## One {#sec-one}\n\ntext\n\n## Two\n"
    assert select(text, "d.md", named, None).span == Span(1, 4)


def test_a_section_takes_its_subsections_and_stops_at_its_own_level():
    chosen = select(DRAFT, "d.md", "One", None)
    assert chosen.span == Span(3, 11)
    assert "".join(chosen.chunk) == "## One\n\nFirst para\ngoes on.\n\n### One.a\n\nSub para.\n"
    assert not chosen.snapped


def test_a_heading_inside_a_code_fence_is_not_a_heading():
    with pytest.raises(CarryRefused, match="no heading"):
        select(DRAFT, "d.md", "not a heading", None)


def test_the_last_section_runs_to_the_end_and_hashes_are_accepted():
    assert select(DRAFT, "d.md", "## Two", None).span == Span(12, 29)


def test_a_repeated_heading_is_refused():
    with pytest.raises(CarryRefused, match="2 headings"):
        select("## A\n\n## A\n", "d.md", "A", None)


def test_blocks_snap_outward_to_whole_blocks():
    chosen = select(DRAFT, "d.md", None, "6-10")
    assert chosen.span == Span(5, 10)
    assert chosen.snapped
    assert not select(DRAFT, "d.md", None, "5-6").snapped


@pytest.mark.parametrize("spec", ["x", "0-2", "4-3", "1-99"])
def test_a_bad_range_is_bad_usage(spec):
    with pytest.raises(UsageRefused):
        select(DRAFT, "d.md", None, spec)


def test_a_range_of_blank_lines_holds_nothing():
    with pytest.raises(CarryRefused, match="only blank"):
        select(DRAFT, "d.md", None, "2-2")


@pytest.mark.parametrize("section, block_range", [(None, None), ("One", "1-2")])
def test_exactly_one_selection_is_needed(section, block_range):
    with pytest.raises(UsageRefused):
        select(DRAFT, "d.md", section, block_range)


def test_insertion_after_a_section_lands_before_the_next_of_its_level():
    assert insertion(DRAFT, "d.md", "One", None) == 11
    assert insertion(DRAFT, "d.md", None, "Two") == 11
    assert insertion(DRAFT, "d.md", None, None) == 29


def test_after_and_before_together_are_bad_usage():
    with pytest.raises(UsageRefused):
        insertion(DRAFT, "d.md", "One", "Two")


def test_inserted_pads_with_one_blank_line_and_ends_lines():
    assert "".join(inserted(["a\n", "b"], 1, ["x"])) == "a\n\nx\n\nb"
    assert "".join(inserted(["a"], 1, ["x\n"])) == "a\n\nx\n"
    assert "".join(inserted(["a\r\n", "\r\n"], 2, ["x"])) == "a\r\n\r\nx\r\n"
    assert "".join(inserted([], 0, ["x\n"])) == "x\n"


def test_removed_leaves_no_doubled_blank_line():
    lines = lines_of("a\n\nb\n\nc\n")
    assert "".join(removed(lines, Span(3, 3))) == "a\n\nc\n"
    assert "".join(removed(lines, Span(5, 5))) == "a\n\nb\n"
    assert "".join(removed(lines, Span(1, 1))) == "b\n\nc\n"
    assert "".join(removed(lines_of("a\nb\nc\n"), Span(2, 2))) == "a\nc\n"


def test_runs_of_blank_lines_and_a_trailing_blank_make_no_empty_block():
    assert blocks(lines_of("a\n\n\nb\n\n")) == [Span(1, 1), Span(4, 4)]
