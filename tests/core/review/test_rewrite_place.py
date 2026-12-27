import json
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _rewrite_place as rp
from chitragupta.core.review import rewrite
from chitragupta.core.review._claim_span import span_at
from chitragupta.core.review.feedback import MAX_TEXT

SYNC = "sample_dt_sync_2023"
WRAPPED = f"Threshold push matched\nthat volume by 71 percent [@{SYNC}]."
DRAFT = f"""# Twins

Opening words.

## Keeping it true

{WRAPPED} It drifts slowly. It ends here.

Emoji \U0001f600 first. Then a second one.

- One item, wrapped
  over two lines. Second sentence.
- Next item.

| Cell one | cell two |
|---|---|

```sh
run the first thing

run the second thing
```

$$
a = b
$$

Title in words
==============

### Deeper

Deep words. Deep words more.

## Other

Repeat this. Repeat this. Unique end. Cited here. [@{SYNC}]. Last one. Pulled. [@{SYNC}] Then more.
"""
TEX = rf"""\section{{Keeping it true}}

It drifts slowly \citep{{{SYNC}}}. It ends here.

\begin{{itemize}}
\item First item here. Second sentence.
\item Next item.
\end{{itemize}}

\begin{{verbatim}}
code line here

more code here
\end{{verbatim}}

\begin{{equation}}
a = b
\end{{equation}}

\begin{{tabular}}{{ll}}
left & right
\end{{tabular}}

\subsection{{Deeper}}

Deep words.
"""


@pytest.fixture(autouse=True)
def _isolated(isolated_config):
    return isolated_config


HEADINGS = "Headings, tables, equations and code cannot be rewritten here."
ONE = "Select words within one paragraph."


def made(text=DRAFT, name="survey.md"):
    draft = config.DRAFTS_DIR / "dt" / name
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(text, encoding="utf-8")
    return draft


def where(text, words, nth=0):
    start = -1
    for _ in range(nth + 1):
        start = text.index(words, start + 1)
    return span_at(text, start, start + len(words))


def picked(words, text=DRAFT, name="survey.md", nth=0):
    draft = made(text, name)
    return rp.selected_at(draft, text, where(text, words, nth))


def refused(words, why, text=DRAFT, name="survey.md", nth=0):
    with pytest.raises(rp.CannotRewrite) as raised:
        picked(words, text, name, nth)
    assert str(raised.value) == why


def test_part_of_a_sentence_widens_to_it():
    held = picked("slowly")
    assert (held.words, held.quote) == ("slowly", "It drifts slowly.")
    assert (held.lead, held.trail) == ("It drifts ", ".")
    assert held.lead + held.words + held.trail == held.quote
    assert isinstance(rp.CannotRewrite("x"), UsageRefused)


def test_white_space_at_the_selections_ends_is_dropped():
    draft = made()
    start = DRAFT.index("It drifts") - 1
    held = rp.selected_at(draft, DRAFT, span_at(DRAFT, start, start + 19))
    assert (held.words, held.quote) == ("It drifts slowly.", "It drifts slowly.")


def test_a_selection_over_two_sentences_keeps_both():
    held = picked("slowly. It ends")
    assert held.quote == "It drifts slowly. It ends here."
    assert held.words == "slowly. It ends"


def test_a_hard_wrapped_sentence_keeps_its_newlines_in_quote():
    held = picked("matched\nthat volume")
    assert held.quote == WRAPPED
    assert held.words == "matched\nthat volume"
    assert rp.whole(held, "It is new.") == f"Threshold push It is new. by 71 percent [@{SYNC}]."


def test_a_sentences_own_citation_belongs_to_it():
    assert picked("Cited here").quote == f"Cited here. [@{SYNC}]."
    assert picked("Last one").quote == "Last one."
    assert picked("Pulled").quote == f"Pulled. [@{SYNC}]"
    assert picked("Then more").quote == "Then more."


def test_whole_is_one_line_with_runs_of_white_space_collapsed():
    held = picked("slowly")
    assert rp.whole(held, "slowly  and\nfast") == "It drifts slowly and fast."
    held = picked("matched")
    assert "\n" not in rp.whole(held, "matched")


def test_columns_count_characters_after_an_emoji():
    held = picked("first")
    assert (held.words, held.quote) == ("first", "Emoji \U0001f600 first.")
    assert held.lead == "Emoji \U0001f600 "


@pytest.mark.parametrize(
    "name,text,words", [("survey.md", DRAFT, "first"), ("ch.tex", TEX, "slowly")]
)
def test_windows_line_ends_give_the_same_words(name, text, words):
    draft = made("", name)
    crlf = text.replace("\n", "\r\n").encode("utf-8")
    draft.write_bytes(crlf)
    read = _as_read_text(crlf)
    assert read == text
    assert rp.selected_at(draft, read, where(read, words)).words == words


def test_a_repeated_sentence_is_refused():
    refused(
        "Repeat this.",
        "These words are in the draft more than once. Select more of the paragraph.",
    )


def test_a_list_item_widens_over_its_own_slice_without_the_marker():
    held = picked("over two")
    assert held.quote == "One item, wrapped\n  over two lines."
    assert picked("Second").quote == "Second sentence."
    assert picked("Next item").quote == "Next item."


def test_a_selection_starting_in_the_marker_keeps_the_words_after_it():
    held = picked("- One item")
    assert (held.words, held.quote.split(",")[0]) == ("One item", "One item")


def test_a_latex_item_and_paragraph():
    assert picked("Second", TEX, "ch.tex").quote == "Second sentence."
    assert picked("First item", TEX, "ch.tex").quote == "First item here."
    held = picked("ends", TEX, "ch.tex")
    assert held.quote == "It ends here."
    assert held.paragraph == rf"It drifts slowly \citep{{{SYNC}}}. It ends here."


@pytest.mark.parametrize(
    "words",
    [
        "ends here.\n\nEmoji",
        "Second sentence.\n- Next",
    ],
)
def test_words_over_more_than_one_block_are_refused(words):
    refused(words, ONE)


def test_a_selection_over_two_latex_items_is_refused():
    refused("Second sentence.\n\\item Next", ONE, TEX, "ch.tex")


@pytest.mark.parametrize(
    "words",
    [
        "Deeper",
        "Cell one",
        "run the second thing",
        "a = b",
        "Title in words",
        "Next item.\n\n| Cell one | cell two |",
    ],
)
def test_a_heading_table_equation_or_code_is_refused(words):
    refused(words, HEADINGS)


@pytest.mark.parametrize("words", ["Keeping it true", "left & right", "more code here", "a = b"])
def test_latex_structure_is_refused(words):
    refused(words, HEADINGS, TEX, "ch.tex")


@pytest.mark.parametrize("words", ["Deeper", "ends here.\n\n\\begin{itemize}"])
def test_latex_headings_and_environments_are_refused(words):
    refused(words, HEADINGS, TEX, "ch.tex")


@pytest.mark.parametrize("size", [0, 1, 2])
def test_nothing_selected_is_refused(size):
    draft = made()
    start = DRAFT.index("words.\n\n") + 6
    span = span_at(DRAFT, start, start + size)
    with pytest.raises(rp.CannotRewrite, match=r"^Select some words first\.$"):
        rp.selected_at(draft, DRAFT, span)


def test_only_a_list_marker_is_nothing_to_rewrite():
    refused("-", "Select some words first.", text="- \n\nWords here.\n")


def test_a_quote_over_the_limit_is_refused():
    text = "Start " + "word " * (MAX_TEXT // 5) + "end.\n"
    refused("word", "Select fewer words.", text)


def test_section_is_none_above_the_first_and_the_innermost_below_one():
    assert picked("Opening").section is None
    assert (picked("Opening").first, picked("Opening").last) == (1, 4)
    held = picked("slowly")
    assert (held.section, held.first, held.last) == ("Keeping it true", 5, 35)
    assert picked("Deep words more").section == "Deeper"
    assert picked("Unique end").section == "Other"


def test_section_at_names_the_nearest_heading_and_its_lines():
    assert rp.section_at(DRAFT, ".md", 1) == (None, 1, 4)
    assert rp.section_at(DRAFT, ".md", 5) == ("Keeping it true", 5, 35)
    assert rp.section_at(DRAFT, ".md", 33) == ("Deeper", 32, 35)
    assert rp.section_at(TEX, ".tex", 3) == ("Keeping it true", 1, 27)
    assert rp.section_at(TEX, ".tex", 26) == ("Deeper", 24, 27)
    assert rp.section_at("Plain.\n", ".md", 1) == (None, 1, 2)


def test_again_finds_a_sentence_that_moved():
    held = picked("slowly")
    moved = "New first line.\n\n" + DRAFT
    found = rp.again(made(moved), moved, held)
    assert (found.words, found.quote, found.lead, found.trail) == tuple(held[:4])
    assert found.first == held.first + 2


def test_again_refuses_a_sentence_that_changed_or_is_now_repeated():
    held = picked("slowly")
    changed = DRAFT.replace("It drifts slowly.", "It drifts quickly.")
    with pytest.raises(rp.CannotRewrite, match="^The sentence has changed since you asked"):
        rp.again(made(changed), changed, held)
    twice = DRAFT + "\nIt drifts slowly.\n"
    with pytest.raises(rp.CannotRewrite, match="more than once"):
        rp.again(made(twice), twice, held)


QUOTED = "Intro.\n\n> Quoted one here.\n> second line goes. Third.\n\nAfter it.\n"


@pytest.mark.parametrize(
    "text,words",
    [
        (QUOTED, "one here"),
        (QUOTED, "Third"),
        ("> Outer.\n>> Inner words.\n", "Inner"),
        ("- > Quoted in an item.\n", "Quoted"),
        ("> Quoted.\n\nPlain. Words.\n", "Quoted.\n\nPlain"),
        ("- Item one.\n  > Quoted.\n", "Quoted"),
    ],
)
def test_a_block_quotation_is_refused(text, words):
    refused(words, "A block quotation cannot be rewritten here.", text)


def test_a_quotation_is_refused_after_structure_and_before_one_paragraph():
    refused("Quoted.\n\n## Head", HEADINGS, "> Quoted.\n\n## Head\n")
    refused("Third.\n\nAfter", "A block quotation cannot be rewritten here.", QUOTED)


def test_a_latex_angle_bracket_is_not_a_quotation():
    assert picked("a > b", "If a > b then it holds.\n", "ch.tex").quote == "If a > b then it holds."


def test_a_nested_list_item_widens_without_its_marker():
    text = "- Outer item.\n    - Inner one here. Inner two.\n"
    held = picked("one", text)
    assert (held.quote, held.lead) == ("Inner one here.", "Inner ")
    assert picked("Deeper", "1. First.\n   2) Deep. Deeper.\n").quote == "Deeper."


@pytest.mark.parametrize(
    "words, text, quote",
    [
        (f"[@{SYNC}]", f"[@{SYNC}]\n", f"[@{SYNC}]"),
        (f"[@{SYNC}]", f"A claim. [@{SYNC}]\n", f"A claim. [@{SYNC}]"),
        (f"@{SYNC}", f"A claim. [@{SYNC}].\n", f"A claim. [@{SYNC}]."),
    ],
)
def test_a_selection_of_only_a_citation_is_its_whole_sentence(words, text, quote):
    assert picked(words, text).quote == quote


@pytest.mark.parametrize("words, text", [("-", "- \n\nWords.\n"), ("1.", "1. \n\nWords.\n")])
def test_a_selection_of_only_an_empty_items_marker_is_refused(words, text):
    with pytest.raises(rp.CannotRewrite):
        picked(words, text)


def test_again_finds_a_sentence_only_rewrapped_since():
    held = picked("drifts slowly")
    rewrapped = DRAFT.replace("It drifts slowly.", "It\ndrifts\nslowly.")
    found = rp.again(made(rewrapped), rewrapped, held)
    assert found.words.split() == ["drifts", "slowly"]
    assert found.quote == "It\ndrifts\nslowly."
    assert rp.whole(found, "x") == "It x."


CASES = json.loads(
    (Path(__file__).parents[2] / "fixtures" / "rewrite_place_cases.json").read_text(
        encoding="utf-8"
    )
)["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case['type']}: {case['name']}")
def test_the_cases_the_webapps_bar_also_answers(case):
    draft = made(case["text"], f"survey.{case['type']}")
    span = span_at(case["text"], case["from"], case["to"])
    if case["reason"] is None:
        held = rp.selected_at(draft, case["text"], span)
        chosen = case["text"][case["from"] : case["to"]]
        assert rewrite._count(chosen) == case["words"]
        assert held.words in chosen
        return
    with pytest.raises(rp.CannotRewrite) as raised:
        rp.selected_at(draft, case["text"], span)
    assert str(raised.value) == case["reason"]
