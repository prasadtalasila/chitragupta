import pytest

from chitragupta.core.policy import opencode, search_options


@pytest.mark.parametrize("line", ["rg --pre $X x content", "rg --pre 'a\x00b' x content"])
def test_an_unread_option_with_a_word_that_cannot_be_placed_is_outside(layout, line):
    assert search_options.judged(line, opencode.recursive, layout) == "outside"


@pytest.mark.parametrize("line", ["rg -tmd x content", "grep -rm5 x content", "fd -emd x"])
def test_a_valued_short_option_with_its_value_attached_reads(layout, line):
    assert search_options.judged(line, opencode.recursive, layout) == "read"
