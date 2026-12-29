import json
import random
import shutil
import subprocess

import pytest

from chitragupta.core.draft import citation_gate
from chitragupta.core.markup import structure
from tests.conftest import REPO_ROOT

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "structure" / "readers.json"
HEADINGS = json.loads(FIXTURE.read_text(encoding="utf-8"))["headings"]

KEPT_MARKDOWN = {
    "level 7": "no reader asks past level 6",
    "right after a prose line": "the author meant a heading",
    "right after a list item": "the author meant a heading",
    "> ## Zeta": "a quoted heading is the source's",
    "- ## Zeta": "a list item's heading opens no section",
    "indented in a list item": "a list item's heading opens no section",
    "\\section{Zeta} in Markdown": "the PDF prints a heading",
    "\\section[z]{Zeta} in Markdown": "the PDF prints a heading",
}
KEPT_LATEX = {
    "\\part": "no reader asks for a part",
    "\\subparagraph": "no reader asks past a paragraph",
    "text before it on the line": "a heading starts its line",
    "after 5\\%": "a heading starts its line",
}


def _pandoc_headings(text: str, latex: bool) -> "list[int] | None":
    result = subprocess.run(
        ["pandoc", "-f", "latex" if latex else "markdown", "-t", "json"],
        input=text.replace("\r\n", "\n"),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode:
        return None
    levels = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("t") == "Header" and "Zeta" in json.dumps(node["c"][2]):
                levels.append(node["c"][0])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(result.stdout))
    return levels


@needs_pandoc
@pytest.mark.parametrize("sample", HEADINGS)
def test_pandoc_reads_the_same_headings_but_for_those_kept(sample):
    kind, _, name = sample.partition(": ")
    latex = kind == "tex"
    text = HEADINGS[sample]["text"].replace("\r\n", "\n")
    said = _pandoc_headings(text, latex)
    if said is None:
        pytest.skip("pandoc reads no unclosed verbatim environment")
    found = [each for each in structure.read(text, latex=latex) if "Zeta" in each.title]
    differs = name in (KEPT_LATEX if latex else KEPT_MARKDOWN)
    assert (bool(found) != bool(said)) is differs
    if found and said and not latex:
        assert [each.level for each in found] == said


def titles(text, latex=False):
    return [(each.line, each.level, each.title) for each in structure.read(text, latex=latex)]


def test_a_heading_says_where_its_words_are():
    text = "One.\n\n##  The `sync` step ##\n\nTwo\n===\n"
    hashed, underlined = structure.read(text)
    assert (hashed.at, text[hashed.start : hashed.end]) == (6, "The `sync` step ##")
    assert (hashed.title, hashed.kind, hashed.last) == ("The `sync` step", "hash", 3)
    assert (underlined.title, underlined.level, underlined.kind) == ("Two", 1, "underlined")


@pytest.mark.parametrize(
    "text, found",
    [
        pytest.param("\\section{A\n  long one}\\label{x}\n", (1, 2, "A long one"), id="two lines"),
        pytest.param("\\section{A % old {\n one}\n", (1, 2, "A one"), id="a comment in it"),
        pytest.param("\\section{Open\n\nNext }\n", (1, 1, "Open"), id="never closed"),
        pytest.param("\\section{50\\% \\{of\\} it}\n", (1, 1, "50\\% \\{of\\} it"), id="escapes"),
        pytest.param("\\section[a {[b]} c]{Long}\n", (1, 1, "Long"), id="brackets in the option"),
        pytest.param("\\section{Open % }\n", (1, 1, "Open % "), id="closed in a comment"),
    ],
)
def test_a_latex_title_runs_to_its_brace(text, found):
    (only,) = structure.read(text, latex=True)
    assert (only.line, only.last, only.title) == (found[0], found[1], found[2].strip())
    assert only.closed is (text.count("}") > 0 and "Open" not in text)


@pytest.mark.parametrize("env", ["verbatim", "lstlisting", "minted", "Verbatim*", "comment"])
def test_an_environment_whose_text_is_shown_or_dropped_holds_no_heading(env):
    text = f"\\begin{{{env}}}\n\\section{{In}}\n\\end{{{env}}}\n\\section{{Out}}\n"
    assert [each.title for each in structure.read(text, latex=True)] == ["Out"]


def test_what_a_latex_comment_opens_or_closes_does_not_count():
    text = "% \\begin{verbatim}\n\\section{A}\n\\begin{verbatim}\n\\section{B}\n\\end{verbatim}\n"
    assert titles(text, latex=True) == [(2, 2, "A")]
    assert len(structure.tex_shown(text)) == len(text)


def test_many_unclosed_environments_are_read_once_each():
    text = "\\begin{verbatim}\n" * 20_000 + "\\section{A}\n"
    assert titles(text, latex=True) == [(20_001, 2, "A")]


def test_lines_are_counted_past_a_form_feed():
    text = "    code\x0c\n\n# One\n\n## References\n\nlisted\n"
    assert [line for line, _, _ in titles(text)] == [4, 6]
    assert structure.references(text) == (5, 8)


@pytest.mark.parametrize(
    "text, span",
    [
        ("# A\n\n## References\n\nx\n\n### B\n\n## References\n", (2, 6)),
        ("# A\n\n##References\n\nx\n", (2, 5)),
        ("# A\n\n<!--\n## References\n-->\n\nReferences\n---\n\nx\n", (6, 10)),
        ("# A\n\n ## References\n\nx\n\n## B\n", (2, 6)),
        ("# A\n\n   ##Bibliography {-}\n\nx\n", (2, 5)),
        ("# A\n\n    ## References\n\nx\n", None),
        ("# A\n\n```\n  ## References\n```\n", None),
        ("<!--\n  ## References\n-->\n", None),
        ("---\na: b\n  ## References\n---\n\nx\n", None),
        ("- a\n\n  ## References\n", None),
        ("- a\n  - b\n\n   ## References\n", None),
        ("- a\n\nx\n\n  ## References\n", (4, 5)),
        ("1. a\n\n  ## References\n", (2, 3)),
        ("\n  ## References\n", (1, 2)),
        ("-     a\n\n  ## References\n", None),
        ("", None),
    ],
)
def test_the_reference_list_is_the_first_section_so_titled(text, span):
    assert structure.references(text) == span


@pytest.mark.parametrize("line", ["  ## References", "##References"])
def test_what_only_opens_the_list_is_a_heading_for_nothing_else(line):
    text = f"# A\n\n{line}\n\nx\n"
    assert structure.markdown_rows(text) == {0: "A"}
    assert structure.sections_titled(text.replace("References", "Other"), "Other".__eq__) == (
        [(2, 5)] if line.startswith("#") else []
    )


def test_without_references_blanks_the_list_and_keeps_every_offset():
    text = "A.\n\n## References\n\nlisted\n\n## Appendix\n\nB.\n"
    kept = structure.without_references(text)
    assert len(kept) == len(text) and "listed" not in kept and "B." in kept
    assert structure.without_references("A.\n") == "A.\n"


@pytest.mark.parametrize(
    "text, rows",
    [
        ("```\na\n```\nb\n", {1, 2, 3}),
        ("```\n\x0ca\n```\nb\n", {1, 2, 3, 4}),
        ("```\na\n\nb\n", set()),
        ("`````\na\n\n```\nb\n", set()),
        ("> ```\n> a\n> ```\n", set()),
        ("<!--\n```\na\n```\n-->\n", {2, 3, 4}),
        ("- b\n\n      ```\n      a\n      ```\n", {3, 4, 5}),
    ],
)
def test_the_rows_of_fenced_code(text, rows):
    assert structure.code_rows(text) == rows


def test_a_fence_past_the_asked_indent_is_left_out():
    text = "- b\n\n      ```\n      a\n      ```\n"
    assert structure.code_rows(text, indent=3) == set()


def test_only_a_heading_written_with_words_outside_code_has_a_row():
    text = "## \n\n## `x`\n\n## Y\n\n\\section{Z}\n"
    assert structure.markdown_rows(text) == {4: "Y"}


PIECES = [
    "# A",
    "## B {-}",
    "x",
    "",
    "```",
    "~~~",
    "<!--",
    "-->",
    "- i",
    "> q",
    "C\n---",
    "\\section{D}",
]


@pytest.mark.parametrize("seed", range(40))
def test_no_heading_is_read_where_the_gate_reads_code(seed):
    rng = random.Random(1_734_000 + seed)
    text = "\n".join(rng.choices(PIECES, k=30)) + "\n"
    prose = citation_gate._blank_code(text, prose_only=True)
    for each in structure.read(text):
        assert prose[each.start : each.end].strip() or each.text.strip() == "-->"
