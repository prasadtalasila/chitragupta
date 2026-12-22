import time

import pytest

from chitragupta.core.draft import quotes

TEXT = "One twin mirrors\nits asset. Another twin does not."


def test_a_hard_wrapped_quote_is_found_as_the_text_spells_it():
    ((start, end),) = quotes.find(TEXT, "One twin mirrors its asset.")
    assert TEXT[start:end] == "One twin mirrors\nits asset."


@pytest.mark.parametrize(
    "words",
    ["*a* twin", "$x_1$ rises", r"\citep{sample_dt_sync_2023}", "Fig.~2", "a (b) [c] d?", "x \\ y"],
)
def test_marks_in_a_quote_are_taken_literally(words):
    text = f"Before {words} after"
    assert quotes.only(text, words) == (7, 7 + len(words))


def test_a_quote_present_twice_is_found_twice_and_is_not_the_only_one():
    text = "It drifts. It drifts."
    assert quotes.find(text, "It drifts.") == [(0, 10), (11, 21)]
    assert quotes.only(text, "It drifts.") is None


def test_overlapping_matches_both_count():
    assert quotes.find("a b a b a", "a b a") == [(0, 5), (4, 9)]


def test_a_blank_or_absent_quote_is_not_found():
    assert quotes.find(TEXT, "  ") == []
    assert quotes.only(TEXT, "nowhere") is None


def test_a_quote_is_whole_words():
    assert quotes.find("concatenated cat, cat's", "cat") == [(13, 16), (18, 21)]
    assert quotes.find("the cat sat. Later the cat saturated", "the cat sat") == [(0, 11)]


def test_many_quotes_in_a_long_draft_are_found_quickly():
    text = "The twin mirrors the asset and drifts. " * 20_000 + "It ends here at last."
    began = time.perf_counter()
    for _ in range(50):
        assert quotes.only(text, "It ends here at last.") is not None
    assert time.perf_counter() - began < 5
