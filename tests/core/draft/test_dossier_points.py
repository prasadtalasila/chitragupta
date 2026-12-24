from pathlib import Path

import pytest

from chitragupta.core.draft.dossier import _points
from chitragupta.core.draft.dossier._points import Entry, parse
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


@pytest.mark.parametrize("label, kind", _points.LABELS.items())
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
        "    **Point:** x",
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
    assert _points.objectives(MD, text) == [(11, "Say why.")]


def test_the_objectives_are_the_list_items_of_that_section_alone():
    text = "- not one\n\n## Learning Objectives\n\n- One.\n- Two.\n\n## Teaching\n\n- not one\n"
    assert _points.objectives(MD, text) == [(5, "One."), (6, "Two.")]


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
