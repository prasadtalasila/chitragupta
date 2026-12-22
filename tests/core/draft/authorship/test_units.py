from pathlib import Path

import pytest

from chitragupta.core.draft.authorship._units import key_of, units
from tests.core.draft.authorship import old_labelling

SAMPLES = Path("docs/examples/sample-project/content/drafts")

MATH = "<!-- equation: energy -->\n<!-- math -->\n```\nE = m * c^2\n```"


def _texts(found, kind=None):
    return [unit.text for unit in found if kind is None or unit.kind == kind]


def _kinds(text, is_tex=False):
    return [unit.kind for unit in units(text, is_tex)]


@pytest.mark.parametrize("path", sorted(SAMPLES.rglob("*.[mt][de]*")), ids=lambda path: path.name)
def test_words_are_todays_words(path):
    text = path.read_text(encoding="utf-8")
    is_tex = path.suffix == ".tex"

    prose = [
        (unit.text, unit.start, unit.end)
        for unit in units(text, is_tex)
        if unit.kind == "word" and not unit.text.startswith(("$", "\\("))
    ]

    old = old_labelling.words(text, is_tex)
    assert old
    assert prose == [(word.text, word.start, word.end) for word in old]


def test_inline_math_is_one_word():
    assert _texts(units("so $a + b$ holds\n", False)) == ["so", "$a+b$", "holds"]
    assert _texts(units("so \\(a + b\\) holds\n", True)) == ["so", "\\(a+b\\)", "holds"]


def test_math_marker_makes_an_equation():
    (before, found, after) = units(f"one\n\n{MATH}\n\ntwo\n", False)

    assert (before.text, after.text) == ("one", "two")
    assert (found.kind, found.key, found.text) == ("equation", "energy", MATH)


def test_a_math_marker_without_a_label_has_no_key():
    (found,) = units("<!-- math -->\n```\nx = 1\n```\n", False)

    assert (found.kind, found.key) == ("equation", None)


def test_a_marker_above_a_tagged_fence_is_code():
    assert _kinds("<!-- math -->\n```python\nx = 1\n```\n") == ["code"]


@pytest.mark.parametrize(
    ("text", "is_tex", "key"),
    [
        ("$$\nx = 1 \\label{eq:x}\n$$\n", False, "eq:x"),
        ("$$x = 1$$\n", True, None),
        ("\\[x = 1\\]\n", True, None),
        ("\\begin{equation}\\label{eq:x}\nx\n\\end{equation}\n", True, "eq:x"),
        ("\\begin{align*}\nx\n\\end{align*}\n", True, None),
    ],
)
def test_display_math_both_formats(text, is_tex, key):
    (found,) = units(text, is_tex)

    assert (found.kind, found.key, found.text) == ("equation", key, text.strip())


def test_dollars_inside_code_are_code():
    assert _kinds("```sh\necho $$ and $$\n```\n") == ["code"]


def test_code_blocks():
    fence = "```python\nx = 1\n\ny = 2\n```"
    assert _texts(units(f"a\n\n{fence}\n\nb\n", False)) == ["a", fence, "b"]
    assert _texts(units("~~~\nx\n```\n~~~\n", False)) == ["~~~\nx\n```\n~~~"]
    assert _kinds("> quoted\n>\n> ```\n> x\n> ```\n") == ["word", "code"]
    listing = "\\begin{lstlisting}\nx = 1\n\\end{lstlisting}"
    assert _texts(units(f"a\n{listing}\nb\n", True)) == ["a", listing, "b"]


def test_two_fences_in_a_row_are_two_blocks():
    assert _texts(units("```\nx\n```\n```\ny\n```\n", False)) == ["```\nx\n```", "```\ny\n```"]


def test_what_is_no_unit():
    assert _texts(units("a `code` b [@k] (1)\n", False)) == ["a", "b", "1"]
    assert "code" not in _kinds("a\n\n    indented\n\nb\n")
    assert "code" not in _kinds("a ```x``` b\n")
    raw = "```{=latex}\n\\emph{word}\n```\n"
    assert _texts(units(raw, False)) == [word.text for word in old_labelling.words(raw, False)]


def test_figure_counts_once():
    marker = "<!-- figure: figures/loop -->\n"
    (found,) = units(marker + "\n" + marker, False)
    assert (found.kind, found.text, found.key) == ("figure", "figures/loop", "figures/loop")

    (found,) = units("\\input{figures/loop.tex}\n% figure: figures/loop\n", True)
    assert (found.kind, found.text) == ("figure", "figures/loop")


def test_a_figure_marker_shown_in_code_is_no_figure():
    assert _kinds("```\n<!-- figure: figures/loop -->\n```\n") == ["code"]


def test_units_come_in_text_order():
    text = f"one\n\n<!-- figure: figures/a -->\n\ntwo $x$\n\n{MATH}\n\n```py\nz\n```\nthree\n"

    found = units(text, False)

    assert [unit.kind for unit in found] == [
        "word",
        "figure",
        "word",
        "word",
        "equation",
        "code",
        "word",
    ]
    assert [unit.start for unit in found] == sorted(unit.start for unit in found)


def test_a_stored_unit_gives_its_key_back():
    assert key_of("equation", MATH) == "energy"
    assert key_of("equation", "\\[x \\label{eq:x}\\]") == "eq:x"
    assert key_of("figure", "figures/a") == "figures/a"
    assert key_of("code", "```\nx\n```") is None
