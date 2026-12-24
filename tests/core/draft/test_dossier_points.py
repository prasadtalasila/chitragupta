import time
from pathlib import Path

import pytest

from chitragupta.core.draft.dossier._points import Entry, has_body, marker_lines, parse
from chitragupta.core.draft.dossier._points_markers import LABELS
from chitragupta.core.draft.dossier._points_objectives import objectives
from tests.skeleton_kit import INTEROP, OVERVIEW, SURVEY, SYNC

MD, TEX = Path("a.md"), Path("a.tex")


def kinds(parsed):
    return [entry.kind for entry in parsed.entries]


def test_a_point_is_a_paragraph_that_opens_with_the_marker():
    parsed = parse(MD, SURVEY)
    assert parsed.unparsed == ()
    assert parsed.entries[0] == Entry(
        kind="point",
        text="Interoperability has levels, and each fails in its own way.",
        support=f"A field guide lists them [@{INTEROP}].",
        citekeys=(INTEROP,),
        uncited=False,
        section="Why Twins Need Standards",
        line=5,
        last=6,
    )
    assert kinds(parsed) == ["point", "point", "figure", "point"]
    assert parsed.entries[3].section == "Keeping State"


@pytest.mark.parametrize("label, kind", LABELS.items())
def test_every_marker_has_its_kind(label, kind):
    assert kinds(parse(MD, f"**{label}:** words\n")) == [kind]
    assert kinds(parse(TEX, f"\\textbf{{{label}:}} words\n")) == [kind]


def test_tex_markers_parse_like_markdown():
    text = (
        "\\section{Why}\n\\label{sec:why}\n\n"
        "\\textbf{Point:} Levels fail.\n"
        f"A guide lists them \\citep{{{INTEROP},{SYNC}}}.\n\n"
        "\\noindent\\textbf{Your result:} The measured gap.\n\n"
        "% \\textbf{Point:} commented out\n"
    )
    parsed = parse(TEX, text)
    assert parsed.unparsed == ()
    assert [(e.kind, e.text, e.citekeys, e.section, e.line) for e in parsed.entries] == [
        ("point", "Levels fail.", (INTEROP, SYNC), "Why", 4),
        ("result", "The measured gap.", (), "Why", 7),
    ]


@pytest.mark.parametrize(
    "code",
    [
        "```\n**Point:** x\n```",
        "~~~\n**Point:** x\n~~~",
        "  ```\n  **Point:** x\n  ```",
        "    x = 1\n    y = 2",
        "    ```\n    **Point:** x\n    ```",
        "<!-- a note\n**Point:** x\n-->",
    ],
)
def test_a_marker_in_a_fence_is_text(code):
    parsed = parse(MD, f"## A\n\n**Point:** real\n\n{code}\n")
    assert [entry.text for entry in parsed.entries] == ["real"]
    assert parsed.unparsed == ()


def test_a_marker_in_a_verbatim_environment_is_text():
    text = "\\begin{verbatim}\n\\textbf{Point:} x\n\\end{verbatim}\n\n\\textbf{Point:} real\n"
    assert [entry.text for entry in parse(TEX, text).entries] == ["real"]


def test_a_line_that_is_one_code_span_stays_in_its_paragraph():
    parsed = parse(MD, "**Point:** Run it.\n`draft gate`\n")
    assert parsed.entries[0].support == "`draft gate`"


def test_crlf_parses_like_lf():
    assert parse(MD, SURVEY.replace("\n", "\r\n")) == parse(MD, SURVEY)


def test_before_you_start_is_not_parsed():
    text = (
        "# T\n\n## 1. Before You Start\n\n### Background\n\nOrdinary prose.\n\n"
        "### Learning Objectives\n\n1. Say why.\n\n## Teaching\n\n**Point:** a\n"
    )
    parsed = parse(MD, text)
    assert ([entry.text for entry in parsed.entries], parsed.unparsed) == (["a"], ())
    assert objectives(MD, text) == [(11, "Say why.")]


def test_the_objectives_are_the_list_items_of_that_section_alone():
    text = "- not one\n\n## Learning Objectives\n\n- One.\n- Two.\n\n## Teaching\n\n- not one\n"
    assert objectives(MD, text) == [(5, "One."), (6, "Two.")]


def test_headings_references_and_the_title_are_not_unparsed():
    text = (
        "---\nlang: en-GB\n---\n\n# Title\n\n## A\n\n### B\n\n**Point:** a\n\n"
        "## References\n\n[1] A. Author.\n"
    )
    parsed = parse(MD, text)
    assert (kinds(parsed), parsed.unparsed) == (["point"], ())


@pytest.mark.parametrize(
    "line",
    [
        "**Point**: broken",
        "Point: broken",
        "- **Point:** broken",
        "**point:** broken",
        "**Point:**",
    ],
)
def test_a_malformed_marker_is_unparsed_and_never_swallowed_by_the_entry_above(line):
    parsed = parse(MD, f"**Point:** good\nIts support.\n{line}\nmore\n")
    assert [(e.text, e.support) for e in parsed.entries] == [("good", "Its support.")]
    assert parsed.unparsed == ((3, f"{line} more"),)


def test_two_markers_with_no_blank_line_between_them_are_two_entries():
    parsed = parse(MD, "## A\n**Serves:** Objective 1\n**Point:** a\nb\n")
    assert [(e.kind, e.support) for e in parsed.entries] == [("serves", ""), ("point", "b")]


def test_ordinary_prose_is_unparsed_with_its_line():
    assert parse(MD, "# T\n\nSome prose\nhere.\n").unparsed == ((3, "Some prose here."),)


def test_uncited_ends_the_supporting_sentence_or_the_point():
    text = "**Point:** a\nIt is so (uncited).\n\n**Point:** b (uncited)\n\n**Point:** (uncited) c\n"
    assert [entry.uncited for entry in parse(MD, text).entries] == [True, True, False]


def test_a_key_cited_twice_is_listed_once():
    parsed = parse(MD, f"**Point:** a [@{SYNC}]\nb [@{SYNC}; @{OVERVIEW}]\n")
    assert parsed.entries[0].citekeys == (SYNC, OVERVIEW)


TYPED = [
    "    **Point:** left",
    "\t**Point:** left",
    "2. **Point:** left",
    "2) Point: left",
    "- - **Point:** left",
    "- [ ] **Point:** left",
    "> **Point:** left",
    "> > **Point:** left",
    ">     **Point:** left",
    "**Points:** left",
    "**Point 3:** left",
    "**Point (new):** left",
    "**Point :** left",
    "**Point** : left",
    "**Point\uff1a** left",
    "**Point.** left",
    "**Point** left",
    "__Point:__ left",
    "_Point:_ left",
    "***Point:*** left",
    "** Point:** left",
    "**POINT:** left",
    "\u00a0**Point:** left",
    "\u200b**Point:** left",
    "**Figure\u00a0idea:** left",
    "**Figure  idea:** left",
    "<b>Point:</b> left",
    "| **Point:** left | x |",
    "[^1]: **Point:** left",
    "## **Point:** left",
]
TYPED_TEX = [
    "\\paragraph{Shadows} \\textbf{Point:} left",
    "\\paragraph{Shadows}\\label{p:s} \\textbf{Point:} left",
    "\\label{x}\\textbf{Point:} left",
    "\\textbf{Point}: left",
    "\\textbf{Point :} left",
    "\\textbf{\\emph{Point:}} left",
    "\\emph{Point:} left",
    "{\\bf Point:} left",
    "\\item \\textbf{Point:} left",
    "\\item[Point:] left",
    "\\noindent \\textbf{Points:} left",
    "\\section{\\textbf{Point:} left}",
    "\\paragraph{X} An added sentence, left",
]


@pytest.mark.parametrize("above", ["", "**Gap:** g\n", "**Gap:** g\n\n"])
@pytest.mark.parametrize("line", TYPED)
def test_a_marker_typed_another_way_is_reported(above, line):
    parsed = parse(MD, f"## A\n\n{above}{line}\nIts support.\n")
    assert all("left" not in entry.text + entry.support for entry in parsed.entries)
    assert any("left" in words for _, words in parsed.unparsed)


@pytest.mark.parametrize("above", ["", "\\textbf{Gap:} g\n", "\\textbf{Gap:} g\n\n"])
@pytest.mark.parametrize("line", TYPED_TEX)
def test_a_tex_marker_typed_another_way_is_reported(above, line):
    parsed = parse(TEX, f"\\section{{A}}\n\n{above}{line}\nIts support.\n")
    assert all("left" not in entry.text + entry.support for entry in parsed.entries)
    assert any("left" in words for _, words in parsed.unparsed)


def test_an_indented_paragraph_is_reported_whole():
    text = "**Point:** a\n\n    **Point:** b\n    Its support.\n\n    code\n"
    assert parse(MD, text).unparsed == ((3, "**Point:** b Its support."),)


def test_a_tex_heading_with_nothing_but_a_label_or_a_comment_after_it_is_a_heading():
    text = "\\section{A}\\label{a}\n\\paragraph{B} % \\textbf{Point:} x\n\\subsection{Long\n"
    assert parse(TEX, text) == parse(TEX, "")
    assert not has_body(TEX, text)


@pytest.mark.parametrize(
    "text",
    [
        "**Point:** a **Point:** b\n",
        "**Point:** a\nIts support. **Gap**: b\n",
        "**Point:** a\nIts support.**Gap:** b\n",
    ],
)
def test_a_marker_joined_to_the_entry_before_it_is_reported(text):
    parsed = parse(MD, text)
    assert (kinds(parsed), len(parsed.unparsed)) == (["point"], 1)
    assert parsed.unparsed[0][1].endswith("b")


def test_a_marker_set_as_code_or_commented_out_is_text():
    text = "**Point:** Open with `**Point:**` <!-- **Gap:** b -->\nx\n"
    assert (kinds(parse(MD, text)), parse(MD, text).unparsed) == (["point"], ())
    tex = "\\textbf{Point:} a % \\textbf{Gap:} b\n"
    assert (kinds(parse(TEX, tex)), parse(TEX, tex).unparsed) == (["point"], ())


@pytest.mark.parametrize(
    "opener",
    [
        "---\n\n**Point:** a\n\n---\n",
        "---\n**Point:** a\n---\n",
        "---\nPoint: a\n---\n",
        "---\nJust a sentence, a.\n---\n",
        "---\nbad: [a\n---\n",
    ],
)
def test_what_stands_between_two_rules_is_not_front_matter(opener):
    parsed = parse(MD, f"{opener}\n**Point:** b\n")
    said = [entry.text for entry in parsed.entries] + [words for _, words in parsed.unparsed]
    assert any("a" in words for words in said)


def test_front_matter_at_the_end_of_the_file_is_all_of_it():
    assert not has_body(MD, "---\ntitle: a\n---")


def test_a_marker_in_before_you_start_is_reported_and_its_prose_is_not():
    text = "## Before You Start\n\nProse.\n\n**Point:** a\n\n- **Gap**: b\n\nExercise 1: c\n"
    parsed = parse(MD, text)
    assert (parsed.entries, [line for line, _ in parsed.unparsed]) == ((), [5, 7])


@pytest.mark.parametrize(
    "path, line, kind",
    [
        (MD, "**Point**: left", "point"),
        (MD, "- **Point:** left", "point"),
        (MD, "    **Point:** left", "point"),
        (MD, "Point: left", "point"),
        (MD, "Prose. **Gap:** left", "gap"),
        (MD, "## **Point:** left", "point"),
        (MD, "- **Your result:** r", "result"),
        (TEX, "\\paragraph{X} \\textbf{Point:} left", "point"),
    ],
)
def test_a_marker_left_in_prose_is_found(path, line, kind):
    assert marker_lines(path, f"Prose.\n\n{line}\n") == [(3, kind)]


@pytest.mark.parametrize(
    "path, text",
    [
        (MD, "**Exercise 3 (Objective 1, easy).** Do it.\n\n**Exercise 4:** Do it.\n"),
        (MD, "**Worked example.** Take a printer.\n\n**Worked example 2: Sort.**\n"),
        (MD, "## Worked example: a printer\n\nThis makes one\npoint: it drifts.\n"),
        (MD, "```\n**Point:** x\n```\n\nThe **point** is this: go.\n"),
        (TEX, "\\paragraph{Gap:} No paper says so.\n"),
    ],
)
def test_finished_prose_holds_no_marker(path, text):
    assert marker_lines(path, text) == []


def test_only_the_list_under_learning_objectives_is_counted():
    text = (
        "## Before You Start\n\n### Background\n\n- A twin.\n- A shadow.\n\n"
        "### Learning Objectives\n\nYou will:\n\n1. One.\n   - inside\n2. Two\n   on.\n\n## B\n"
    )
    assert objectives(MD, text) == [(12, "One."), (14, "Two")]


def test_without_that_heading_the_last_list_of_before_you_start_is_counted():
    text = "## Before You Start\n\n- A twin.\n- A shadow.\n\nYou will:\n\n1. One.\nlazy\n2. Two.\n"
    assert objectives(MD, text) == [(8, "One."), (10, "Two.")]
    assert objectives(MD, text.replace("You will:\n\n", "")) == [(6, "One."), (8, "Two.")]
    tex = (
        "\\section{Before You Start}\n\\begin{itemize}\n\\item A.\n\\end{itemize}\n"
        "\\begin{enumerate}\n  \\item One.\n\\end{enumerate}\n"
    )
    assert objectives(TEX, tex) == [(6, "One.")]
    assert objectives(MD, "## Before You Start\n\nNone.\n") == objectives(MD, "## A\n") == []


@pytest.mark.parametrize(
    "line",
    [
        "**Exercise " + "1" * 400,
        "**Exercise" + " 1" * 400,
        "\\a*" * 400 + "x",
        "abcd)" * 400,
        "**Point" + "(a)" * 400,
        "**Point" + " " * 4000 + "x",
        "\\label{x}" * 400 + "x",
        "> - 1. " * 400 + "x",
        "*" * 4000 + "x",
    ],
)
def test_no_line_makes_the_markers_slow(line):
    started = time.perf_counter()
    parse(Path("s.md"), f"# T\n\n{line}\n")
    parse(Path("s.tex"), f"\\section{{T}}\n\n{line}\n")
    assert time.perf_counter() - started < 5


def test_a_header_with_a_line_of_prose_is_not_front_matter():
    found = parse(Path("s.md"), "---\ntitle: x\nA sentence of prose.\n---\n\n# T\n")
    assert any("A sentence of prose." in text for _, text in found.unparsed)


@pytest.mark.parametrize(
    "text",
    [
        "# T\n\n    ```\n    a\n\nProse.\n\n    **Point:** A claim.\n",
        "# T\n\n**Point:** A claim.\n\n    ```\n    a\n",
    ],
)
def test_a_point_beside_a_fence_that_never_closes_is_not_lost(text):
    found = parse(Path("s.md"), text)
    said = [entry.text for entry in found.entries] + [text for _, text in found.unparsed]
    assert any("A claim." in one for one in said)
