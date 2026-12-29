import pytest

from chitragupta.core.draft import quotes
from chitragupta.core.review._reader_places import place_of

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
