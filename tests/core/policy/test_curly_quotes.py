from dataclasses import replace

import pytest

from chitragupta.core.policy import line_reader
from chitragupta.core.policy.actions import Command, ReadFile
from chitragupta.core.policy.scope import READ, VARIABLE, Scope
from chitragupta.core.policy.several import decide_all, decide_quoted
from chitragupta.core.policy.terminal import answer

SINGLE = ["‘", "’", "‚", "‛"]
DOUBLE = ["“", "”", "„"]
STRAIGHT = {**dict.fromkeys(SINGLE, "'"), **dict.fromkeys(DOUBLE, '"')}
MARKS = [*SINGLE, *DOUBLE]
OTHERS = ["codex", "opencode"]
ADVICE = (
    "PowerShell reads the curly quotes in this line as straight ones. Put the text in straight "
    "double quotes, or leave the marks out."
)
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
    assert (curly.verdict, curly.reason) == (straight.verdict, straight.reason)
    assert curly.message.startswith(straight.message)
    assert curly.message.endswith(f". {ADVICE}")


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
    found = asked(line, harness, layout)
    assert found.verdict == "deny"
    assert ADVICE not in found.message


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("mark", MARKS)
def test_a_deny_rule_reads_a_curly_quote_in_a_webapp_session(layout, webapp, harness, mark):
    line = f"{mark}curl{mark} https://example.com"
    assert asked(line, harness, layout, webapp).verdict == "deny"


@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("line", REFUSED)
def test_claude_code_still_asks(layout, line, mark):
    assert asked(line.format(q=mark), "claude", layout).verdict == "ask"


def judged(line, layout, scope=READ):
    return decide_quoted([Command(line)], scope, layout)


@pytest.mark.parametrize("mark", MARKS)
def test_the_webapp_asks_about_a_mark_that_ends_a_straight_string_early(layout, mark):
    quote = STRAIGHT[mark]
    line = f"{SEARCH} {quote}x{mark}; git clean -fdx; {mark}y{quote}"
    assert decide_all([Command(line)], READ, layout).verdict == "allow"
    found = judged(line, layout)
    assert (found.verdict, found.reason, found.grants) == ("ask", "not_plain", ())


@pytest.mark.parametrize("mark", MARKS)
def test_the_webapp_refuses_a_marked_line_the_straight_one_is_refused_for(layout, mark):
    straight = decide_all([Command("curl https://example.com")], READ, layout)
    found = judged(f"{mark}curl{mark} https://example.com", layout)
    assert found == replace(straight, message=f"{straight.message} {ADVICE}")


def test_the_webapp_keeps_the_stricter_answer_of_the_line_as_written(layout):
    asks, denies = "ls \u201cdocs\u201d", "ls *.md \u201c~\u201d"
    assert decide_all([Command(line_reader.straightened(asks))], READ, layout).verdict == "allow"
    assert judged(asks, layout) == decide_all([Command(asks)], READ, layout)
    assert judged(denies, layout) == decide_all([Command(denies)], READ, layout)
    assert judged(denies, layout).verdict == "deny"


@pytest.mark.parametrize(
    "line", ["ls docs", "curl https://example.com", f"{SEARCH} 'x'", "python -m pytest"]
)
def test_the_webapp_judges_a_line_without_a_mark_as_before(layout, line):
    assert judged(line, layout) == decide_all([Command(line)], READ, layout)
    assert decide_quoted([ReadFile("docs/\u201ca\u201d")], READ, layout) == decide_all(
        [ReadFile("docs/\u201ca\u201d")], READ, layout
    )


def test_an_earlier_answer_covers_a_marked_line_only_when_both_readings_are_covered(layout):
    line = "pytest \u201ctests\u201d"
    assert judged(line, layout).grants == (("line", line), ("line", 'pytest "tests"'))
    assert judged("pytest \u2019x", layout).grants == ()


def test_a_marked_line_offers_a_draft_only_when_both_readings_name_it(layout):
    snapshot = "python -m chitragupta.draft dossier snapshot content/drafts/{} --label {}"
    named = judged(snapshot.format("rag/a.md", "\u201cx\u201d"), layout)
    assert named.bind == "content/drafts/rag/a.md"
    other = judged(snapshot.format("rag/a\u201c\u201d.md", "x"), layout)
    assert (other.verdict, other.reason, other.bind, other.grants) == (
        "ask",
        "outside_scope",
        None,
        (),
    )


def test_a_sign_off_only_one_reading_finds_keeps_its_card(layout):
    line = "python -m chitragupta.draft s\u201c\u201dpec sign content/drafts/book"
    assert decide_all([Command(line)], READ, layout).reason == "unlisted"
    assert judged(line, layout).reason == "sign_off"


@pytest.mark.parametrize("line", HARMLESS)
@pytest.mark.parametrize("scope", [READ, Scope("content/drafts/rag/rag.md")])
def test_the_webapp_answers_harmless_typographic_text_as_before(layout, line, scope):
    assert judged(line, layout, scope).verdict == decide_all([Command(line)], scope, layout).verdict
