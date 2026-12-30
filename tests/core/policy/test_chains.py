import os
import sys

import pytest

from chitragupta.core.policy import environment, rejudged, several, spelling
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.policy.several import decide_all

DIGEST = "content/drafts/digest/dta/digest.md"
SCOPE = Scope(DIGEST)
PY = "python -P -m chitragupta"


@pytest.fixture
def tree(layout):
    (layout.content / "drafts" / "digest" / "dta").mkdir(parents=True)
    (layout.root / DIGEST).write_text("a\n", encoding="utf-8")
    (layout.content / "parsed").mkdir()
    (layout.content / "parsed" / "k.passages.json").write_text("[]\n", encoding="utf-8")
    return layout


def _decided(line, layout, scope=SCOPE):
    return decide_all([Command(line)], scope, layout)


def _shape(line, layout, scope=SCOPE):
    decision = _decided(line, layout, scope)
    return decision.verdict, decision.reason


@pytest.mark.parametrize(
    "line, scope",
    [
        (f'{PY}.draft retrieve search "twin" --log {DIGEST} 2>&1', SCOPE),
        (f"{PY}.draft render {DIGEST} 2>&1", SCOPE),
        (f"{PY}.draft render {DIGEST} 2>&1", TERMINAL),
    ],
)
def test_a_bare_redirect_keeps_the_allow_of_a_write(tree, line, scope):
    assert _shape(line, tree, scope) == ("allow", "listed")
    assert _shape(line.removesuffix(" 2>&1"), tree, scope) == ("allow", "listed")


def test_a_pipe_after_a_write_still_asks(tree):
    line = f'{PY}.draft retrieve search "twin" --log {DIGEST} 2>&1 | head'
    assert _shape(line, tree) == ("ask", "not_plain")


CHAINS = [
    f"{PY}.corpus ledger k; {PY}.corpus ledger --collections k; ls content/drafts",
    f"{PY}.draft gate {DIGEST} && {PY}.review digest {DIGEST}",
    f"cat {DIGEST} && {PY}.draft paper k | grep -n -i -C 2 'twin'",
    f"ls -la content/drafts 2>&1; wc -l {DIGEST}",
    f"{PY}.draft gate {DIGEST} 2>&1 | tail -5 && {PY}.draft retrieve search x --log {DIGEST}",
]


@pytest.mark.parametrize("line", CHAINS)
def test_a_chain_of_allowed_parts_allows(tree, line):
    assert _decided(line, tree).verdict == "allow"


@pytest.mark.parametrize(
    "line",
    [
        f"cat {DIGEST} && cat {DIGEST} > content/out.md",
        f"cat {DIGEST}; rm x",
        f"cat {DIGEST} | sh",
        f"cat {DIGEST} && cat {DIGEST} | sh",
        f"cat {DIGEST} & cat {DIGEST}",
        f"cat {DIGEST} || rm x",
        f"cat {DIGEST}; cd .. ; cat {DIGEST}",
        f"cat '{DIGEST}; rm x'",
        f"cat {DIGEST}; LC_ALL=C cat {DIGEST}",
        f"cat {DIGEST};",
        f"{PY}.review digest {DIGEST} && cat {DIGEST}",
        f"{PY}.draft retrieve search x --log {DIGEST} 2>&1; cat {DIGEST}",
        f"cat {DIGEST}; cat {DIGEST} 2>&1 2>&1",
    ],
)
def test_a_chain_with_anything_else_is_not_allowed(tree, line):
    assert _decided(line, tree).verdict != "allow", line


def test_a_chain_with_an_asking_part_keeps_the_typed_lines_card(tree):
    line = f"{PY}.draft gate {DIGEST} && {PY}.draft dossier init content/drafts/x.md"
    decision = _decided(line, tree)
    assert (decision.verdict, decision.reason) == ("ask", "not_plain")
    assert decision.grant is None and decision.grants == ()


def test_a_chain_with_a_denied_part_denies(tree):
    (tree.root / ".env").write_text("KEY=x\n", encoding="utf-8")
    line = f"{PY}.draft gate {DIGEST} && cat .env"
    assert _shape(line, tree) == ("deny", "secret_file")


def test_a_chain_refused_on_the_whole_line_stays_refused(tree):
    line = f"cat {DIGEST}; {PY}.corpus sync"
    assert _shape(line, tree) == ("deny", "always_denied")


@pytest.mark.parametrize("scope", [READ, SCOPE])
@pytest.mark.parametrize(
    "line",
    [
        'cat content/parsed/k.passages.json | grep -i -E "twin|model"',
        "cat content/parsed/k.passages.json | grep -c twin",
        "cat content/parsed/k.passages.json | grep -n -i -C 2 'digital twin'",
        'cat content/parsed/k.passages.json | grep -in -A3 -B 1 -m 5 "a\\|b"',
        "cat content/parsed/k.passages.json 2>&1 | grep -v -w -F 'x'",
        "cat content/parsed/k.passages.json | wc -l",
        f"{PY}.draft paper k | grep -n -i -C 2 'twin'",
        'python -m chitragupta.draft paper k --json | grep -n -i -C 2 "digital twin"',
    ],
)
def test_a_grep_or_wc_trailer_after_a_read_allows(tree, scope, line):
    assert _decided(line, tree, scope).verdict == "allow", line


@pytest.mark.parametrize(
    "line",
    [
        "cat content/a.md | grep -f /etc/passwd",
        "cat content/a.md | grep -r x",
        "cat content/a.md | grep 'x' content/b.md",
        "cat content/a.md | grep -e x",
        "cat content/a.md | grep",
        "cat content/a.md | grep x y",
        "cat content/a.md | grep -C x 'y'",
        "cat content/a.md | grep 'x' | sh",
        "cat content/a.md | grep 'x' | head",
        "cat content/a.md | wc -c",
        "cat content/a.md | wc -l content/b.md",
        'cat content/a.md | grep "$(id)"',
        f"{PY}.draft retrieve search x --log {DIGEST} | grep -c x",
    ],
)
def test_any_other_grep_or_wc_trailer_is_not_allowed(tree, line):
    assert _decided(line, tree).verdict != "allow", line


@pytest.mark.parametrize("scope", [READ, SCOPE])
@pytest.mark.parametrize(
    "line",
    [
        f"wc -l {DIGEST} content/parsed/k.passages.json",
        f"wc -w -c -m {DIGEST}",
    ],
)
def test_wc_on_project_paths_is_a_read(tree, scope, line):
    assert _shape(line, tree, scope) == ("allow", "read_root")


@pytest.mark.parametrize("line", ["wc -l ../x.md", "wc -L content/a.md", "wc content/a.md -l"])
def test_wc_elsewhere_or_with_another_option_is_not_allowed(tree, line):
    assert _decided(line, tree).verdict != "allow", line


SHOW = "python -I /tmp/s/show.py content/parsed/k.passages.json"


@pytest.mark.parametrize(
    "line",
    [
        'grep -n -i "twin (PS is an objective)" content/a.md',
        "cat content/a.md 'x (printenv)'",
        "cat content/a.md | grep -c 'a; ps e'",
        f'{PY}.draft retrieve search "a (PS is an objective)"',
    ],
)
def test_a_quoted_phrase_is_never_a_program_for_the_environment_check(tree, line):
    assert not environment.prints_environment(line), line
    assert _decided(line, tree).reason != "environment"


@pytest.mark.parametrize(
    "line",
    [
        "ps e",
        "'ps' e",
        "printenv",
        "env",
        "cat content/a.md; printenv",
        "sh -c 'x; printenv'",
        'bash -c "x (ps e)"',
        "python -c \"import subprocess; subprocess.run('printenv')\"",
        "python -m timeit 'x; ps e'",
        "awk 'BEGIN{system(\"printenv\")}' content/a.md",
        'echo "$(printenv)"',
        'echo "`ps e`"',
        'cat content/a.md "x (ps e)',
        'xargs "x; ps e"',
        f'{SHOW} "x" | ps e',
        f'{SHOW} "twin (PS is an objective)" --ctx 3',
    ],
)
def test_every_real_environment_print_is_still_caught(line):
    assert environment.prints_environment(line), line


@pytest.mark.parametrize(
    "line, masked",
    [
        ("cat 'a (b)'", "cat q"),
        ('cat "a; b" x', "cat q x"),
        ("cat a\\'b 'c'", "cat a\\'b q"),
        ('cat "a$b"', None),
        ('cat "a`b`"', None),
        ("cat 'a", None),
        ("cat a", "cat a"),
    ],
)
def test_quoted_masked_replaces_each_literal_quoted_word(line, masked):
    assert spelling.quoted_masked(line) == masked


def test_a_part_the_rule_cannot_read_counts_as_a_write():
    assert several._writes("cat a | sort", SCOPE)
    assert not several._writes("cat a | head", SCOPE)


@pytest.fixture
def links(tree):
    (tree.root / ".env").write_text("KEY=x\n", encoding="utf-8")
    (tree.root / ".git").mkdir()
    (tree.root / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (tree.content / "a.md").write_text("a\n", encoding="utf-8")
    return tree


OPTION_PATTERNS = [
    "cat content/a.md | grep '--file=content/slink'",
    "cat content/a.md | grep '--file=.env'",
    'cat content/a.md | grep "-fcontent/envlink"',
    "cat content/a.md | grep '--file=.git/config'",
    "cat content/a.md | grep '--file=/etc/shadow'",
    'cat content/a.md | grep -c "-e"',
    "cat content/a.md | grep '-'",
    f"{PY}.draft paper k --json | grep -n -i -C 2 '--file=.env'",
    "cat content/a.md; cat content/a.md | grep '--file=.env'",
    "grep -n '--file=.env' content/a.md",
    'grep -n "-fcontent/a.md" content/a.md',
    "grep -n '--' content/a.md",
    "grep '-e' content/a.md",
    "head -n '-5' content/a.md",
    "sed -n '-1p' content/a.md",
    "cat '--' content/a.md",
]


@pytest.mark.parametrize("line", OPTION_PATTERNS)
def test_a_quoted_word_that_reads_as_an_option_is_never_allowed(links, line):
    assert _decided(line, links).verdict != "allow", line


@pytest.mark.parametrize(
    "line",
    [
        "cat content/a.md | grep 'a-b'",
        'cat content/a.md | grep -c "x-ray"',
        "grep -n 'a-b' content/a.md",
        "grep -e '-f' content/a.md",
    ],
)
def test_a_pattern_holding_a_dash_after_its_first_letter_still_allows(links, line):
    assert _decided(line, links).verdict == "allow", line


@pytest.mark.parametrize(
    "line",
    [
        "cat .env | grep K",
        "cat .git/config | wc -l",
        "cat .env 2>&1",
        "cat content/a.md; cat .env | head",
    ],
)
def test_a_trailer_never_turns_a_deny_into_an_ask(links, line):
    assert _shape(line, links) == ("deny", "secret_file"), line


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_trailer_on_a_read_of_the_scope_file_denies(links):
    os.symlink(links.scope_dir, links.content / "slink")
    assert _shape("cat content/slink/x | wc -l", links) == ("deny", "scope_file")


def test_an_allowed_chain_carries_its_last_parts_decision(tree):
    decision = _decided(f"cat {DIGEST}; {PY}.draft render {DIGEST}", tree)
    alone = _decided(f"{PY}.draft render {DIGEST}", tree)
    assert (decision.verdict, decision.reason, decision.row) == ("allow", "listed", alone.row)
    assert decision.row is not None


STAMP = f"{PY}.draft dossier stamp {DIGEST}"
MARK = f"{PY}.draft tokens mark {DIGEST} --skill draft-reviser"
GATE = f"{PY}.draft gate {DIGEST}"


@pytest.mark.parametrize(
    "line",
    [f"{GATE}; {MARK}", f"{STAMP}; {MARK}", f"{STAMP} && {MARK}", f"{STAMP} 2>&1; {MARK}"],
)
def test_a_draft_bound_writer_before_a_chitragupta_command_allows(tree, line):
    assert _shape(line, tree) == ("allow", "listed")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft retrieve search x --log {DIGEST}; {MARK}",
        f"{STAMP}; cat {DIGEST}",
        f"{STAMP}; {PY}.draft dossier set-language {DIGEST} en-GB",
    ],
)
def test_a_chain_past_a_writer_stays_unallowed_unless_every_part_is_draft_bound(tree, line):
    assert _decided(line, tree).verdict != "allow"


def test_a_command_that_is_not_chitragupta_is_never_draft_bound():
    assert not rejudged.draft_bound(("cat", DIGEST), SCOPE)
