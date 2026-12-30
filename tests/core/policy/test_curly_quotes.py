import pytest

from chitragupta.core.policy import line_reader
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.scope import VARIABLE
from chitragupta.core.policy.terminal import answer

SINGLE = ["‘", "’", "‚", "‛"]
DOUBLE = ["“", "”", "„"]
STRAIGHT = {**dict.fromkeys(SINGLE, "'"), **dict.fromkeys(DOUBLE, '"')}
MARKS = [*SINGLE, *DOUBLE]
OTHERS = ["codex", "opencode"]
SEARCH = "python -m chitragupta.draft retrieve search"

REFUSED = [
    "rm {q}papers/a.pdf{q}",
    "echo x > {q}refs.bib{q}",
    "{q}git{q} clean -fdx",
    "g{q}{q}it clean -fdx",
    "cd {q}content{q} && rm ledger.sqlite",
    "{q}curl{q} https://example.com",
    "{q}cg{q} draft spec sign content/drafts/book",
]
HARMLESS = [
    "rg “digital twin” docs",
    "rg ‘digital twin’ docs",
    'rg "“|”" docs',
    'rg "author’s" docs',
    "rg author’s docs",
    "grep -n '[“”]' docs/a.md",
    'git commit -m "Fix the author’s name"',
    "git commit -m 'Fix the author’s name'",
    'git commit -m "Quote “digital twin”"',
    "echo don’t",
    "cat docs/author’s.md",
    "rm content/drafts/rag/it’s.md",
    f'{SEARCH} "author’s view"',
    f'{SEARCH} "the “digital twin” idea"',
    f"{SEARCH} “digital twin”",
]


@pytest.fixture
def webapp(tmp_path):
    folder = tmp_path / "chitragupta-webapp-a1b2c3"
    folder.mkdir()
    file = folder / "scope-0123456789abcdef"
    file.write_bytes(b"read\n")
    return {VARIABLE: str(file)}


def asked(line, harness, layout, environ=None):
    return answer([Command(line)], harness, environ or {}, layout)


@pytest.mark.parametrize("mark", MARKS)
def test_each_mark_is_read_as_the_straight_quote_of_its_kind(mark):
    assert line_reader.straightened(f"a {mark}b{mark}") == f"a {STRAIGHT[mark]}b{STRAIGHT[mark]}"


@pytest.mark.parametrize("line", ["a 'b' \"c\"", "«a»", "‟a‟", "′a″", ""])
def test_a_line_without_one_has_no_second_reading(line):
    assert line_reader.straightened(line) is None


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("line", REFUSED)
def test_a_curly_quote_refuses_what_the_straight_one_does(layout, harness, mark, line):
    straight = asked(line.format(q=STRAIGHT[mark]), harness, layout)
    assert straight.verdict == "deny"
    curly = asked(line.format(q=mark), harness, layout)
    assert (curly.verdict, curly.message, curly.reason) == (
        straight.verdict,
        straight.message,
        straight.reason,
    )


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("mark", MARKS)
def test_a_mark_that_ends_a_straight_string_early_is_refused(layout, harness, mark):
    quote = STRAIGHT[mark]
    line = f"{SEARCH} {quote}x{mark}; git clean -fdx; {mark}y{quote}"
    assert asked(line, harness, layout).verdict == "deny"


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", HARMLESS)
def test_harmless_typographic_text_still_passes(layout, webapp, harness, line):
    assert asked(line, harness, layout).verdict == "pass"
    assert asked(line, harness, layout, webapp).verdict == "pass"


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("text", ["'author’s view'", "author’s"])
def test_a_mark_that_leaves_a_string_open_refuses_a_chitragupta_line(layout, harness, text):
    assert asked(f"{SEARCH} {text}", harness, layout).verdict == "deny"


@pytest.mark.parametrize("harness", OTHERS)
def test_a_refusal_of_the_line_as_written_stays(layout, harness):
    line = "ls *.md “x”"
    assert asked(line_reader.straightened(line), harness, layout).verdict == "pass"
    assert asked(line, harness, layout).verdict == "deny"


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("mark", MARKS)
def test_a_deny_rule_reads_a_curly_quote_in_a_webapp_session(layout, webapp, harness, mark):
    line = f"{mark}curl{mark} https://example.com"
    assert asked(line, harness, layout, webapp).verdict == "deny"


@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("line", REFUSED)
def test_claude_code_still_asks(layout, line, mark):
    assert asked(line.format(q=mark), "claude", layout).verdict == "ask"
