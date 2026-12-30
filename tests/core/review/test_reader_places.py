import json

import pytest

from chitragupta.core.draft import quotes
from chitragupta.core.review._reader_places import Layout, place_of
from tests.conftest import REPO_ROOT

MD = """# Twin basics

A cold-path report should not be reading a message broker. Another sentence.

| Load | Rate |
|---|---|
| 10 MB a day | 926 bit/s |

```python
value = poll(sensor)
total += 1
```

$$T_s = 1 / f_s$$

$$
x = y
  + z
$$

Table: Load against rate.

The first. Second one.

- A listed item. And a second sentence.

Spread over
two lines, the end. Then more.
"""
MD_CASES = [
    ("a message broker", "A cold-path report should not be reading a message broker."),
    ("926 bit/s", "| 10 MB a day | 926 bit/s |"),
    ("poll(sensor)", "value = poll(sensor)"),
    ("T_s", "$$T_s = 1 / f_s$$"),
    ("y\n  + z", "$$\nx = y\n  + z\n$$"),
    ("Load against", "Table: Load against rate."),
    ("Twin basics", "# Twin basics"),
    ("first. Second", "The first. Second one."),
    ("second sentence", "And a second sentence."),
    ("A listed item. And", "A listed item. And a second sentence."),
    ("two lines, the end", "Spread over\ntwo lines, the end."),
]

TEX = r"""\section{A cold start}

A cold-path report should not be reading a message broker. Another sentence.

\begin{tabular}{ll}
\hline
Load & Rate \\
10 MB a day & 926 bit/s \\
\hline
\end{tabular}

\begin{verbatim}
value = poll(sensor)
total += 1
\end{verbatim}

\begin{equation}
T_s = 1 / f_s
\end{equation}

\begin{figure}
\caption{The twin, drawn with {braces} inside.}
\end{figure}

The first. Second one.

\begin{itemize}
\item A listed item. And a second sentence.
\end{itemize}
"""
TEX_CASES = [
    ("a message broker", "A cold-path report should not be reading a message broker."),
    ("926 bit/s", "10 MB a day & 926 bit/s \\\\"),
    ("Load &", "Load & Rate \\\\"),
    ("poll(sensor)", "value = poll(sensor)"),
    ("T_s", "\\begin{equation}\nT_s = 1 / f_s\n\\end{equation}"),
    ("with {braces}", "\\caption{The twin, drawn with {braces} inside.}"),
    ("A cold start", "\\section{A cold start}"),
    ("first. Second", "The first. Second one."),
    ("second sentence", "And a second sentence."),
]


FILED = json.loads((REPO_ROOT / "tests/fixtures/reader_places.json").read_text("utf-8"))


def placed(text, quote, latex):
    start, end = quotes.only(text, quote)
    first, last = place_of(text, start, end, latex=latex)
    return text[first:last]


@pytest.mark.parametrize(("quote", "place"), MD_CASES)
def test_the_place_of_a_quote(quote, place):
    assert placed(MD, quote, False) == place


@pytest.mark.parametrize(("quote", "place"), MD_CASES)
def test_the_place_of_a_quote_in_text_with_crlf(quote, place):
    crlf = MD.replace("\n", "\r\n")
    assert placed(crlf, quote, False) == place.replace("\n", "\r\n")


@pytest.mark.parametrize(("quote", "place"), TEX_CASES)
def test_the_place_of_a_quote_in_latex(quote, place):
    assert placed(TEX, quote, True) == place


@pytest.mark.parametrize(("quote", "place"), TEX_CASES)
def test_the_place_of_a_quote_in_latex_with_crlf(quote, place):
    crlf = TEX.replace("\n", "\r\n")
    assert placed(crlf, quote, True) == place.replace("\n", "\r\n")


@pytest.mark.parametrize("end", ["\n", "\r\n"])
@pytest.mark.parametrize("start", ["Table: ", ": "])
def test_a_captions_place_leaves_out_the_tables_marker_line(start, end):
    caption = f"{start}Where to start{end}when building a first twin."
    table = f"| a | b |{end}|---|---|{end}| 1 | 2 |"
    text = f"{table}{end}{end}{caption}{end}<!-- table: start-here -->{end}{end}More.{end}"
    assert placed(text, "a first twin", False) == caption


def test_a_quote_touching_two_places_takes_both():
    text = "One sentence here.\n| a | b |\n"
    assert placed(text, "here.\n| a", False) == "One sentence here.\n| a | b |"


def test_a_table_row_with_an_option_after_its_end_and_a_wide_column_spec():
    text = "\\begin{tabular}{p{3cm}l}\nx & y \\\\[2pt]\nz & w \\\\\n\\end{tabular}\n"
    assert placed(text, "z &", True) == "z & w \\\\"
    assert placed(text, "x &", True) == "x & y \\\\[2pt]"


def test_a_table_with_a_starred_width_and_an_option_has_its_header_skipped():
    text = "\\begin{tabular*}{\\textwidth}[t]{ll}\nx & y\n\\end{tabular*}\n"
    assert placed(text, "x & y", True) == "x & y"


def test_an_unclosed_caption_runs_to_the_end_of_the_text():
    text = "\\caption{open words\n"
    assert placed(text, "open", True) == "\\caption{open words"


def test_an_image_in_markdown_is_a_caption():
    text = "Before it.\n\n![The twin, drawn](figures/twin.png){width=50%}\n\nAfter it.\n"
    assert placed(text, "drawn", False) == "![The twin, drawn](figures/twin.png){width=50%}"


def test_a_quote_in_a_comment_is_its_line():
    text = "Words.\n\n<!-- a note about words -->\n\nMore.\n"
    assert placed(text, "about words", False) == "<!-- a note about words -->"


def test_a_quote_starting_on_a_list_marker_has_the_sentence_after_it():
    text = "- A listed item. And more.\n"
    assert placed(text, "- A listed", False) == "A listed item."


@pytest.mark.parametrize(
    ("text", "quote", "latex", "place"),
    [
        ("Words.\n\n- \n\nMore.\n", "-", False, "-"),
        ("Words.\n\n1. \n\nMore.\n", "1.", False, "1."),
        ("\\begin{itemize}\n\\item\n\\end{itemize}\n", "\\item", True, "\\item"),
        ("Say here.\n\n- \n", "here. -", False, "Say here.\n\n-"),
    ],
)
def test_a_quote_touching_an_empty_list_item_is_placed(text, quote, latex, place):
    assert placed(text, quote, latex) == place


@pytest.mark.parametrize(
    "head", ["\\begin{tabular}{ll\n", "\\begin{tabular}[t\n", "\\begin{tabular}{ll}[t\n"]
)
def test_a_mistyped_column_spec_places_the_quote_without_failing(head):
    text = head + "x & y \\\\\nz & w \\\\\n\\end{tabular}\n"
    assert placed(text, "z &", True)
    assert placed("Prose here.\n\n" + text, "Prose", True) == "Prose here."


def test_a_wrapped_table_caption_is_one_place():
    text = "Before.\n\nTable: first line of\ncaption second.\n\nAfter it.\n"
    assert placed(text, "second", False) == "Table: first line of\ncaption second."


def test_an_image_whose_alt_text_has_a_citation_and_a_line_break_is_one_place():
    text = "Before.\n\n![A twin [@sample_dt_sync_2023]\nand its plant](figures/a.png)\n\nAfter.\n"
    assert placed(text, "its plant", False) == (
        "![A twin [@sample_dt_sync_2023]\nand its plant](figures/a.png)"
    )


@pytest.mark.parametrize(
    "caption",
    [
        "\\caption [Short]{The long caption words.}",
        "\\captionof{table}{The long caption words.}",
        "\\caption*{The long caption words.}",
        "\\subcaption{The long caption words.}",
    ],
)
def test_latex_captions_with_options_are_one_place(caption):
    text = f"Before it.\n\n{caption}\n\nAfter it.\n"
    assert placed(text, "long caption", True) == caption


@pytest.mark.parametrize(
    "heading",
    [
        "\\section[Short]{The long title words}",
        "\\chapter[S]{The long title words}",
        "\\subparagraph{The long title words}",
        "\\part{The long title words}",
        "\\subsection*{The long title words}",
        "\\section{The long\ntitle words}",
    ],
)
def test_latex_headings_are_one_place(heading):
    text = f"{heading}\n\nAfter it.\n"
    assert placed(text, "title words", True) == heading


@pytest.mark.parametrize(
    ("row", "quote"),
    [
        ("a & \\makecell{p\\\\q} & b \\\\", "q}"),
        ("a & \\multicolumn{2}{c}{x \\\\ y} \\\\", "y}"),
        ("a & b \\\\*[1pt]", "a &"),
    ],
)
def test_a_row_end_inside_braces_does_not_split_the_row(row, quote):
    text = f"\\begin{{tabular}}{{ll}}\n{row}\nc & d \\\\\n\\end{{tabular}}\n"
    assert placed(text, quote, True) == row


def test_a_row_after_option_and_star_starts_clean_and_headers_are_not_rows():
    text = (
        "\\begin{longtable}{ll}\nh1 & h2 \\\\\n\\endfirsthead\nh1 & h2 \\\\\n\\endhead\n"
        "a & b \\\\*[1pt]\n\\addlinespace[2pt]\nc & d \\\\\n\\end{longtable}\n"
    )
    assert placed(text, "c &", True) == "c & d \\\\"
    assert placed(text, "a &", True) == "a & b \\\\*[1pt]"


def test_an_unclosed_caption_in_verbatim_takes_in_nothing_after_it():
    text = "\\begin{verbatim}\n\\caption{never closed\n\\end{verbatim}\n\nProse after it. More.\n"
    assert placed(text, "Prose after", True) == "Prose after it."
    assert placed(text, "never closed", True) == "\\caption{never closed"


def test_an_unclosed_caption_ends_at_its_paragraph():
    text = "\\caption{never closed\n\nProse after it. More.\n"
    assert placed(text, "Prose after", True) == "Prose after it."


def test_a_layout_is_worked_out_once_for_many_quotes():
    layout = Layout(MD, False)
    first = layout.place(*quotes.only(MD, "926 bit/s"))
    assert first == layout.place(*quotes.only(MD, "926 bit/s"))
    assert layout.fixed is layout.fixed and layout.blocks is layout.blocks


def test_square_brackets_that_are_not_an_image_are_prose():
    assert (
        placed("A note. ![not an image] here. Then more.\n", "here", False)
        == "A note. ![not an image] here."
    )


@pytest.mark.parametrize("draft", FILED, ids=[each["format"] for each in FILED])
def test_a_change_of_these_places_hides_every_finding_already_filed(draft):
    latex = draft["format"] == "latex"
    for end in ("\n", "\r\n"):
        text = draft["text"].replace("\n", end)
        found = {
            row["what"]: placed(text, row["quote"].replace("\n", end), latex)
            for row in draft["places"]
        }
        assert found == {row["what"]: row["place"].replace("\n", end) for row in draft["places"]}
