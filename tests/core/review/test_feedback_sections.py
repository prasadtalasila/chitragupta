import pytest

from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review._feedback_sections import lines_of

MD = """# Title

Opening words.

## One

First.

### Inside

```sh
## not a heading
```

## Two

Second.

## One

Again.
"""
TEX = "\\section{One}\na\n\\subsection{In}\nb\n\\section{Two}\nc\n"


def test_a_section_includes_its_subsections_and_stops_at_the_next():
    assert lines_of(MD, ".md", "One", 5) == (5, 14)
    assert lines_of(MD, ".md", "Inside", None) == (9, 14)
    assert lines_of(MD, ".md", "Two", None) == (15, 18)


def test_the_last_section_runs_to_the_end():
    assert lines_of(MD, ".md", "One", 19) == (19, 22)


def test_no_title_is_the_text_above_the_first_section():
    assert lines_of(MD, ".md", None, None) == (1, 4)
    assert lines_of("# Title\n\nWords.\n", ".md", None, None) == (1, 4)


def test_a_title_is_matched_with_its_white_space_folded():
    assert lines_of(MD, ".md", "  Two ", None) == (15, 18)


def test_a_repeated_title_needs_its_line():
    with pytest.raises(UsageRefused, match='"One" heads several sections, at lines 5 and 19'):
        lines_of(MD, ".md", "One", None)
    with pytest.raises(UsageRefused, match="lines 5 and 19"):
        lines_of(MD, ".md", "One", 7)


def test_an_unknown_title_names_the_sections_there_are():
    with pytest.raises(UsageRefused, match='No section is titled "Title".*One, Inside, Two, One'):
        lines_of(MD, ".md", "Title", None)
    with pytest.raises(UsageRefused, match="The draft has no sections"):
        lines_of("Words.\n", ".md", "One", None)


def test_latex_sections():
    assert lines_of(TEX, ".tex", "One", None) == (1, 4)
    assert lines_of(TEX, ".tex", "In", None) == (3, 4)
    assert lines_of(TEX, ".tex", "Two", None) == (5, 7)


SETEXT = (
    "Title\n=====\n\nOpening.\n\nOne\n---\n\nFirst.\n\n### Inside\n\nMore.\n\nTwo\n---\n\nSecond.\n"
)


def test_a_setext_section_is_named_and_bounded():
    assert lines_of(SETEXT, ".md", "One", None) == (6, 14)
    assert lines_of(SETEXT, ".md", "Two", None) == (15, 19)
    assert lines_of(SETEXT, ".md", None, None) == (1, 5)


def test_a_title_underlined_with_equals_is_no_section():
    with pytest.raises(UsageRefused, match="Its sections are: One, Inside, Two."):
        lines_of(SETEXT, ".md", "Title", None)
