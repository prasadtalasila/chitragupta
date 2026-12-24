import pytest

from chitragupta.core.draft.book._labels import END, START, place_labels, place_section_labels


def test_the_labels_and_the_start_marker_follow_the_chapter_heading():
    text, left = place_labels("\\chapter{Why}\nBody.\n", "ch-1", ["ch-1", "sec-1"])
    assert left is None
    assert text == "\\chapter{Why}\\label{ch-1}\\label{sec-1}\\zlabel{cg-start-ch-1}\nBody.\n"


def test_a_label_the_text_already_defines_is_not_defined_again():
    text, left = place_labels("\\chapter{Why}\\label{ch-1}\nBody.\n", "ch-1", ["ch-1", "sec-1"])
    assert left is None
    assert text.count("\\label{ch-1}") == 1
    assert "\\label{sec-1}\\zlabel{cg-start-ch-1}" in text


@pytest.mark.parametrize(
    "shown",
    [
        "\\begin{verbatim}\n\\label{ch-1}\n\\end{verbatim}\n",
        "\\verb|\\label{ch-1}|\n",
        "% \\label{ch-1}\n",
    ],
)
def test_a_label_shown_in_code_or_a_comment_still_gets_the_real_one(shown):
    text, left = place_labels("\\chapter{Why}\n" + shown, "ch-1", ["ch-1"])
    assert left is None
    assert text.startswith("\\chapter{Why}\\label{ch-1}\\zlabel{cg-start-ch-1}\n")


@pytest.mark.parametrize(
    "heading",
    ["\\chapter{A {nested} title}", "\\chapter*{Preface}", "\\chapter[Short]{Long title}"],
)
def test_a_heading_on_one_line_takes_its_labels_after_its_closing_brace(heading):
    text, left = place_labels(heading + "\nBody.\n", "u", ["u"])
    assert left is None
    assert text.startswith(heading + "\\label{u}\\zlabel{cg-start-u}\n")


def test_an_escaped_brace_does_not_close_the_heading():
    text, left = place_labels("\\chapter{A \\} b}\nBody.\n", "u", ["u"])
    assert left is None
    assert text.startswith("\\chapter{A \\} b}\\label{u}")


def test_a_heading_that_spans_lines_is_left_alone_and_said_so():
    original = "\\chapter{A\nB}\nBody.\n"
    assert place_labels(original, "u", ["u"]) == (original, "its \\chapter spans lines")


def test_a_heading_that_never_closes_is_left_alone():
    original = "\\chapter{A"
    assert place_labels(original, "u", ["u"]) == (original, "its \\chapter spans lines")


def test_a_heading_pandoc_wrapped_takes_its_labels_after_the_brace_on_the_next_line():
    text = "\\chapter{Vocabulary and levels of\nintegration}\\label{ch-x-vocabulary}\n\nBody.\n"
    placed, left = place_labels(text, "ch-x", ["ch-x"], wrapped=True)
    assert left is None
    assert placed.startswith(
        "\\chapter{Vocabulary and levels of\nintegration}\\label{ch-x}\\zlabel{cg-start-ch-x}\\label{ch-x-vocabulary}"
    )


def test_a_wrapped_heading_that_never_closes_is_left_alone_and_said_so():
    original = "\\chapter{A\nB\n"
    assert place_labels(original, "u", ["u"], wrapped=True) == (
        original,
        "its \\chapter never closes",
    )


def test_a_file_with_no_chapter_is_left_alone_and_said_so():
    original = "\\section{A}\n"
    assert place_labels(original, "u", ["u"]) == (original, "it has no \\chapter")


def test_the_marker_names_are_one_pair():
    assert (START, END) == ("cg-start-", "cg-end-")


def test_each_section_takes_the_label_of_the_outline_section_in_its_place():
    text = "\\chapter{C}\nx\n\\section{A {b}}\\label{c-a}\nx\n\\section*{B}\nx\n"
    placed, left = place_section_labels(text, ["sec-a", "sec-b"])
    assert left is None
    assert placed == (
        "\\chapter{C}\nx\n\\section{A {b}}\\label{sec-a}\\label{c-a}\nx\n"
        "\\section*{B}\\label{sec-b}\nx\n"
    )


def test_a_section_label_the_chapter_writes_itself_is_not_defined_again():
    text = "\\section{A}\\label{sec-a}\n\\section{B}\n\\label{sec-b}\n"
    assert place_section_labels(text, ["sec-a", "sec-b"]) == (text, None)


def test_a_section_title_wrapped_by_pandoc_or_with_a_short_title_takes_its_label():
    text = "\\section[A long\ntitle]{A long\ntitle\\footnote{x}}\n"
    placed, left = place_section_labels(text, ["sec-a"])
    assert left is None and placed.endswith("\\footnote{x}}\\label{sec-a}\n")


def test_a_section_shown_in_code_or_commented_out_is_not_a_section():
    shown = "\\begin{verbatim}\n\\section{Shown}\\label{sec-a}\n\\end{verbatim}\n% \\section{Old}\n"
    placed, left = place_section_labels(shown + "\\section{A}\n", ["sec-a"])
    assert left is None and placed == shown + "\\section{A}\\label{sec-a}\n"


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("\\section{A}\n", "it has 1 section(s) where the outline has 2"),
        ("\\section{A}\n\\section{B\n", "a \\section never closes"),
    ],
)
def test_sections_that_cannot_be_matched_are_left_alone_and_said_so(text, why):
    assert place_section_labels(text, ["sec-a", "sec-b"]) == (text, why)
