import pytest

from chitragupta.core.markup import _markdown_readings
from chitragupta.core.draft import citation_gate

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"


def gate_ids(text: str, *, latex: bool = False) -> set[str]:
    return {key for _, key in citation_gate.extract_citekeys(text, latex=latex)}


SETEXT_SHAPES = [
    f"`\n-\n`@{OVERVIEW}`\n-\n",
    f"`\n-\n`<!--@{OVERVIEW}\n-->\n",
    f"- `\n  --\n`@{OVERVIEW}`\n-\n",
    f"`\n=\n`@{OVERVIEW}`\n",
]
NEXT_ITEM_SHAPES = [
    f"1.\n1.\n-\n    @{OVERVIEW}\n",
    f"1.\n1. [](@{OVERVIEW})\n-- -\n.\n",
    f"1.\n\n1.\n-\n    @{OVERVIEW}\n",
    f"1.\n\n1. [](@{OVERVIEW})\n-- -\n.\n",
    f"i.\nii.\n-\n    @{OVERVIEW}\n",
    f"i.\nii. [](@{OVERVIEW})\n-- -\n.\n",
    f"I)\nII)\n-\n    @{OVERVIEW}\n",
    f"i.\n\nii.\n-\n    @{OVERVIEW}\n",
]
COMMENT_REST_SHAPES = [
    f"<!--\n-->\u3000\n -\n<!--@{OVERVIEW}-->\n",
    f"><!--\n-->\x0c\n>- -\n[](@{OVERVIEW})\n",
    f"><!--\n-->x\n>- -\n[](@{OVERVIEW})\n",
]
LAZY_QUOTE_SHAPES = [
    f"> x\n>\n    @{OVERVIEW}\n",
    f"> - a\n>\n      @{OVERVIEW}\n",
    f"> x\n> ----- -\n x  y [](@{OVERVIEW})\n",
    f"> x\n> ----- -\n\t x  y [](@{OVERVIEW})\n",
    f"><!--\n-->\x0c\n----- -\n x  y [](@{OVERVIEW})\n",
]
LINE_COMMENT_SHAPES = [
    f"<!---->--\n<!--@{OVERVIEW}\n-->\n-\n",
    f"<!---->\ne\n -\n<!--\n\ne\n -\n-->\n[](@{OVERVIEW})\n",
    f"\\` `\n-\n@{OVERVIEW}. `\n",
    f"<!---->\n-- -\n.\n\n<!--@{OVERVIEW}-->\n -\n",
    f"<!----><!---->[](@{OVERVIEW})\n -\n>\n",
    f"- <!----><!---->[](@{OVERVIEW})\n   -\n>\n",
    f"`c``\n-\n@{OVERVIEW}. `\n",
    f"<!-->\n\n><!--\n-->x\n- -\n> [](@{OVERVIEW})\n",
    f"<!----\n\n><!--\n-->x\n- -\n> [](@{OVERVIEW})\n",
    f"> <!---->[](@{OVERVIEW})\n>  -\n> x\n",
    f"> <!----><!---->[](@{OVERVIEW})\n>  -\n> x\n",
]


@pytest.mark.parametrize(
    "text",
    SETEXT_SHAPES
    + NEXT_ITEM_SHAPES
    + COMMENT_REST_SHAPES
    + LAZY_QUOTE_SHAPES
    + LINE_COMMENT_SHAPES,
)
def test_a_citation_another_reading_of_the_blocks_sees_is_gated(text):
    assert gate_ids(text) == {OVERVIEW}


@pytest.mark.parametrize(
    "text",
    [
        f"Heading\n-------\n\nText @{OVERVIEW}.\n",
        f"Some `code` here.\n\nTitle\n=====\n\n`@{SYNC}` and @{OVERVIEW}.\n",
        f"1. one\n2. two @{OVERVIEW}\n\n---\n",
        "plain prose, a [link](http://x) and a `span`\n",
        "A `closed` span\n----------------\n",
        "<!-- a closed comment -->\n---\n",
        "<!-- a -->\n- -\n",
        "x -->\n\n- -\n",
        "> a quote\n\n    code after a blank line\n",
        "- an item\n  its own continuation\n",
        "<!-- figureref: a-figure -->: what matters\n",
        "<!-- a note -->\nText under it.\n",
        "(@a) an example\n\nText.\n",
    ],
)
def test_no_extra_reading_runs_on_ordinary_prose(text):
    assert _markdown_readings.extra(text) == []


def test_a_nested_example_marker_after_an_example_list_is_also_read_as_a_citation():
    assert gate_ids(f"(@a) x\n\n- @{OVERVIEW}. y\n") == {OVERVIEW}


def test_an_indented_line_after_a_quote_and_a_blank_line_stays_code():
    assert gate_ids(f"> a\n\n    @{OVERVIEW}\n") == set()


def test_a_real_heading_and_its_code_are_read_as_before():
    text = f"Title\n=====\n\n`@{SYNC}` and @{OVERVIEW}.\n"
    assert gate_ids(text) == {OVERVIEW}


def test_a_top_level_example_marker_still_defines_a_label():
    assert gate_ids(f"(@{OVERVIEW}) An example.\n\nAs in (@{OVERVIEW}).\n") == set()


def test_a_definitions_lazy_line_is_also_read_as_ending_at_a_list_marker():
    assert gate_ids(f"Term\n: def `\n1. @{OVERVIEW} `\n") == {OVERVIEW}


@pytest.mark.parametrize(
    "text, keys",
    [
        ("\\cite{} x", {""}),
        ("\\citep[p.~2]{ } x", {""}),
        (f"\\cite{{{OVERVIEW},,{SYNC}}}", {OVERVIEW, SYNC}),
        (f"\\cite{{{OVERVIEW}, }}", {OVERVIEW}),
    ],
)
def test_an_empty_latex_key_group_is_reported(text, keys):
    assert gate_ids(text, latex=True) == keys
    assert gate_ids(text) == keys
