import pytest

from chitragupta.core.draft.book._labels import END, START, place_labels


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
