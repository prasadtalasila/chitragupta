import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "chitragupta" / "core"
SHAPES = {
    "a heading": r"#\{|#\+|\^#|\\A#|\(\?:sub\)|\\\\(?:chapter|section)|^ *#+ ?$|^## ",
    "a code fence": r"`\{3|```|~~~|~\{3|verbatim\b",
    "a comment": r"<!--\.\*|<!--\(|\(\?<!\\\\\)%|<!--\|",
    "the reference list": r"References|Bibliography",
}
STRING_TESTS = ("startswith", "lstrip")

RULE = """
Ask chitragupta/core/markup/structure.py where a draft's headings, fenced code, comments and
reference list are, and state a limit of your own as a filter over its answer. A pattern that reads
something else goes in EXCEPTIONS with its reason.
"""
GATE = "the citation gate's own reading, which structure.py asks"
OURS = "a dossier file this program writes, not a draft"
SPEC = "a book's spec.md: a sign-off holds digests of its spans, so a new reading would unsign it"
VALE = "what Vale is given, or a copy of what vale.ini skips; a config file calls no module"
LATEXDIFF = "what latexdiff wrote, not a draft"
MARKER = "one marker this program defines, with what stands under it"
ANSWER = "an agent's answer or a person's words, not a draft"
EXCEPTIONS = {
    "markup/_markdown_inert.py": GATE,
    "markup/_markdown_openers.py": GATE,
    "markup/_markdown_lines.py": GATE,
    "markup/_markdown_readings.py": GATE,
    "markup/tex_comments.py": "a figure's source",
    "markup/_prose_lines.py": SPEC + "; carry's blocks count an unclosed fence as open, too",
    "draft/spec/_base.py": SPEC,
    "draft/_figure_places.py": "a parsed paper's Markdown",
    "draft/references_section.py": "the marker of a line known to be a heading",
    "draft/draft_title.py": "the words of a title structure.py found",
    "draft/book/_labels.py": "the LaTeX pandoc wrote for a chapter",
    "draft/draft_diff/_redline.py": LATEXDIFF,
    "draft/draft_diff/_titles.py": LATEXDIFF,
    "draft/draft_diff/_revlog.py": OURS,
    "draft/style/latex.py": VALE,
    "draft/style/profile.py": VALE,
    "draft/style/_tables.py": "what in a sentence holds no number",
    "draft/style/_typeset.py": "closed comments only: a broken one still hides its URL",
    "draft/authorship/_units.py": "offsets a stored journal holds",
    "draft/carry/fingerprints.py": OURS,
    "draft/carry/selection.py": ANSWER,
    "draft/dossier/_argument.py": OURS,
    "draft/dossier/_citekeys.py": OURS,
    "draft/dossier/_figure_conventions.py": OURS,
    "draft/dossier/_language.py": OURS,
    "draft/dossier/_scope_read.py": OURS,
    "draft/dossier/known_words.py": OURS,
    "draft/dossier/_outline.py": OURS,
    "draft/dossier/_outline_add.py": OURS,
    "draft/dossier/_pick_command.py": OURS,
    "draft/dossier/_points_text.py": "which rows the gate reads as code are a fence's",
    "draft/dossier/_scope_fill.py": OURS,
    "draft/dossier/_skeleton.py": OURS,
    "draft/dossier/_stage.py": OURS,
    "draft/dossier/_stage_cuts.py": OURS,
    "draft/dossier/_status_facts.py": OURS,
    "draft/render_output/_citeproc.py": "whether the list's own heading is an underlined one",
    "draft/render_output/_equation_captions.py": MARKER,
    "draft/render_output/_figure_captions.py": MARKER,
    "draft/render_output/_math.py": MARKER,
    "draft/render_output/_math_symbols.py": OURS,
    "draft/render_output/_pandoc.py": "any fence, unclosed too: loading fvextra in vain is harmless",
    "review/_claims.py": MARKER,
    "review/_reader_places.py": "a heading's own words, as a place",
    "review/_units.py": MARKER,
    "review/citation_coverage/_place.py": "a title's lines, left out of the section above it",
    "review/verbatim_digest/_runs.py": MARKER,
    "review/feedback/_checks.py": ANSWER,
    "review/feedback/_rewrite_reply.py": ANSWER,
    "review/_verbatim_quote.py": ANSWER,
    "review/feedback/rewrite.py": "an evidence note's title",
}


def _patterns(source: str) -> "list[tuple[int, str]]":
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        name = ast.unparse(node.func)
        if name.startswith("re.") or name.split(".")[-1] in STRING_TESTS:
            for part in ast.walk(ast.Module([ast.Expr(each) for each in node.args], [])):
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    found.append((node.lineno, part.value))
    return found


def readings(source: str) -> "list[str]":
    return [
        f"{line}: {shape}"
        for line, pattern in _patterns(source)
        for shape, looks in SHAPES.items()
        if re.search(looks, pattern)
    ]


def _by_file() -> "dict[str, list[str]]":
    paths = [CORE / "acronyms.py"]
    for layer in ("markup", "draft", "review"):
        paths += sorted((CORE / layer).rglob("*.py"))
    named = {path.relative_to(CORE).as_posix(): path.read_text(encoding="utf-8") for path in paths}
    for own in ("markup/structure.py", "markup/_shown.py"):
        named.pop(own)
    return {name: found for name, source in named.items() if (found := readings(source))}


def test_no_other_module_reads_a_drafts_structure():
    found = {name: lines for name, lines in _by_file().items() if name not in EXCEPTIONS}
    assert not found, RULE + str(found)


def test_every_exception_still_holds_a_pattern():
    assert EXCEPTIONS.keys() - _by_file().keys() == set()


def test_the_scan_sees_each_pattern_this_replaced():
    old = [
        r're.compile(r"^#{1,6}\s*(?:[\d.]+\s*)?References\s*$")',
        r're.compile(r"^(#{1,4})\s+(.*?)\s*$")',
        r're.compile(r"^\s*\\(chapter|(?:sub){0,2}section|paragraph)\*?\{(.*)$")',
        r're.compile(r"^\\section\*?\{")',
        r're.compile(r" {0,3}(`{3,}|~{3,})")',
        r're.compile(r"\s{0,3}(```|~~~)")',
        r're.compile(r"<!--.*?-->", re.DOTALL)',
        r're.compile(r"(?<!\\)%.*$", re.MULTILINE)',
        'line.startswith("# ")',
    ]
    assert [line for line in old if not readings(line)] == []
