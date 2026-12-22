import pytest

from chitragupta.core.review import _claim_span, citation_provenance

SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"

FIXTURES = {
    "percent": (f"Errors fell by 40\\% after sync \\citep{{{SYNC}}}.\n", True),
    "math": (f"A gain $\\alpha$ of two holds \\citep{{{SYNC}}}.\n", True),
    "interval": (f"Scores lie in [0, 1] for every twin [@{SYNC}].\n", False),
    "link": (f"See [the guide](https://example.org) for twins [@{SYNC}].\n", False),
    "locator": (f"Twins drift without resync [see @{SYNC}, p. 3].\n", False),
    "emph": (f"Twins are \\emph{{rarely}} exact \\citep{{{SYNC}}}.\n", True),
    "ref": (f"As in Figure~\\ref{{fig:loop}}, twins drift \\citep{{{SYNC}}}.\n", True),
}


def _slice(lines, span):
    if span["from_line"] == span["to_line"]:
        return lines[span["from_line"] - 1][span["from_col"] : span["to_col"]]
    first = lines[span["from_line"] - 1][span["from_col"] :]
    middle = lines[span["from_line"] : span["to_line"] - 1]
    last = lines[span["to_line"] - 1][: span["to_col"]]
    return "\n".join([first, *middle, last])


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_each_claim_the_core_builds_has_a_span_holding_its_sentence(name):
    text, latex = FIXTURES[name]
    lines = text.splitlines()
    [(line, citekey, _claim)] = citation_provenance.claims(text, latex=latex)
    span = _claim_span.span_of(lines, line, citekey)
    assert _slice(lines, span) == lines[0]


def test_a_wrapped_sentence_spans_its_lines_and_leaves_its_neighbours_out():
    text = (
        "> The twin is old. Factories schedule maintenance\n"
        f">   with quantum annealers [@{FACTORY}]. Lines run [@{SYNC}].\n"
    )
    lines = text.splitlines()
    span = _claim_span.span_of(lines, 2, FACTORY)
    assert span == {"from_line": 1, "from_col": 19, "to_line": 2, "to_col": 53}
    assert _slice(lines, span).endswith(f"annealers [@{FACTORY}].")
    assert _slice(lines, _claim_span.span_of(lines, 2, SYNC)) == f"Lines run [@{SYNC}]."


def test_a_block_that_is_not_plain_prose_gives_the_whole_block():
    lines = ["Intro.", "", f"- Twins drift. They resync [@{SYNC}]", "  every hour."]
    span = _claim_span.span_of(lines, 3, SYNC)
    assert span == {"from_line": 3, "from_col": 0, "to_line": 4, "to_col": 13}


def test_a_citation_outside_every_block_gives_its_line():
    assert _claim_span.span_of(["  ", f"[@{SYNC}]"], 9, SYNC) == {
        "from_line": 9,
        "from_col": 0,
        "to_line": 9,
        "to_col": 0,
    }


def test_a_sentence_holding_no_key_falls_back_to_the_block():
    lines = ["Twins drift. Twins resync."]
    assert _claim_span.span_of(lines, 1, SYNC) == {
        "from_line": 1,
        "from_col": 0,
        "to_line": 1,
        "to_col": 26,
    }


@pytest.mark.parametrize("passage", ["Twins", "drift. They", "end.\nNext\u2028line"])
def test_a_character_range_is_read_back_from_its_span(passage):
    text = "# Head\n\nTwins drift. They end.\nNext\u2028line.\n"
    start = text.index(passage)
    span = _claim_span.span_at(text, start, start + len(passage))
    assert _slice(text.split("\n"), span) == passage
