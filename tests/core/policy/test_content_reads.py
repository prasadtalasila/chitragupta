import os
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy import lines, opencode, reach, spelling, terminal
from chitragupta.core.policy.actions import Command, Tool
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.several import decide_all
from chitragupta.core.policy.scope import READ, TERMINAL, Scope

DRAFT = Path("content", "drafts", "rag", "survey.md").as_posix()
SCOPES = [READ, Scope(DRAFT)]


def _shape(decision):
    return decision.verdict, decision.reason


def _line(line, layout, scope=READ):
    return _shape(decide_all([Command(line)], scope, layout))


def _absolute(layout, line):
    return line.replace("content/", f"{layout.content.as_posix()}/")


def _both(layout, line):
    if sys.platform == "win32":
        return [line]
    return [line, _absolute(layout, line)]


@pytest.fixture
def tree(layout):
    (layout.content / "dossiers" / "survey").mkdir(parents=True)
    (layout.root / ".claude" / "skills" / "x").mkdir(parents=True)
    (layout.root / "docs").mkdir()
    (layout.content / "drafts" / "rag" / "survey.md").write_text("a\n", encoding="utf-8")
    return layout


ROWS = [
    "ls -la content/drafts/",
    "ls -t content/drafts/",
    "ls -al content/drafts",
    "ls -lh content/drafts",
    "ls -ltr content/drafts",
    "ls -1tS content/drafts",
    "ls -dF content/drafts",
    'grep -n "a\\|b\\|c" content/drafts/rag/survey.md',
    "grep -n 'a\\|b\\|c' content/drafts/rag/survey.md",
    'grep -n "^\\(a\\|b\\)\\.x" content/drafts/rag/survey.md',
    'grep -n "a|b" content/drafts/rag/survey.md',
    'sed -n "1,5p" content/drafts/rag/survey.md',
    "cat content/drafts/rag/survey.md 2>&1 | head -30",
    "cat content/drafts/rag/survey.md 2>&1",
    "cat content/drafts/rag/survey.md | head",
    "cat content/drafts/rag/survey.md | tail -n 5",
    "ls -la content/drafts/ 2>&1 | tail -5",
    "ls -lR content/drafts",
    "ls -laR content/dossiers/survey",
    "ls -R .claude/skills",
    "grep -r x content/drafts",
    "grep -R -n x content/drafts .claude/skills",
    "grep -r -e x content",
    "grep -rn x content/drafts",
    "grep -ri x content/drafts",
    "grep -rl x content/drafts",
    "grep -rnw x content/drafts",
    "grep -n 'a$' content/drafts/rag/survey.md",
]


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("line", ROWS)
def test_a_safe_read_inside_content_allows(tree, scope, line):
    for spelled in _both(tree, line):
        assert _line(spelled, tree, scope) == ("allow", "read_root"), spelled


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize(
    "line",
    [
        "python -m chitragupta.draft retrieve search x 2>&1 | head -30",
        'python -P -m chitragupta.draft retrieve search "a b" 2>&1 | head -60',
        "python -m chitragupta.draft retrieve search x | tail -n 20",
        "python -m chitragupta.draft retrieve search x 2>&1",
    ],
)
def test_a_listed_command_with_a_trailer_allows_as_listed(tree, scope, line):
    assert _line(line, tree, scope) == ("allow", "listed")


@pytest.mark.parametrize(
    "line, scope",
    [
        ("python -m chitragupta.draft retrieve search x | head", READ),
        (f"python -m chitragupta.review agenda {DRAFT} | head", READ),
        (f"python -m chitragupta.review provenance {DRAFT} 2>&1", READ),
        ("python -m chitragupta.figure sync --check content/drafts/rag/figures | head", READ),
        (
            "python -m chitragupta.figure sync --check content/drafts/rag/figures | head",
            Scope(DRAFT),
        ),
        ("python -m chitragupta.draft render --help | head", Scope(DRAFT)),
    ],
)
def test_a_listed_read_with_a_trailer_allows(tree, line, scope):
    assert _line(line, tree, scope) == ("allow", "listed")


def test_a_filing_aid_with_a_trailer_asks_in_the_terminal(tree):
    line = f"python -m chitragupta.review agenda {DRAFT} | head"
    assert _line(line, tree, TERMINAL) == ("ask", "not_plain")


@pytest.mark.parametrize(
    "line",
    [
        f"python -m chitragupta.draft dossier init {DRAFT} 2>&1 | head -3",
        f"python -m chitragupta.draft render {DRAFT} | head",
        f"python -m chitragupta.draft retrieve search x --log {DRAFT} | head -1",
        "python -m chitragupta.figure sync content/drafts/rag/figures | head",
        "python -m chitragupta.figure sync content/drafts/rag/figures -- --check | head",
        f"python -m chitragupta.review agenda {DRAFT} | head",
        f"python -m chitragupta.review digest {DRAFT} 2>&1 | head",
        f"python -m chitragupta.review provenance {DRAFT} | tail -5",
    ],
)
def test_an_allowed_write_with_a_trailer_asks_as_not_plain(tree, line):
    assert _line(line, tree, Scope(DRAFT)) == ("ask", "not_plain")
    assert _line(line.split(" |")[0].removesuffix(" 2>&1"), tree, Scope(DRAFT))[0] == "allow"


@pytest.mark.parametrize(
    "line, shape",
    [
        ('grep -n "a$" content/a.md', ("deny", "expansion")),
        ('grep -n "$(x)" content/a.md', ("deny", "moved")),
        ("grep -n a$ content/a.md", ("deny", "expansion")),
        ("grep -rnE x content", ("ask", "read_outside")),
        ("grep -rnP x content", ("ask", "read_outside")),
        ("grep -in x content/a.md", ("ask", "other_program")),
        ("grep -rn x docs", ("ask", "read_outside")),
        ("grep -rc x content", ("deny", "moved")),
        ("grep -rnC2 x content", ("deny", "moved")),
        ("grep -rn 'a$' content", ("deny", "scope_file")),
    ],
)
def test_the_shapes_beside_a_dollar_and_a_grep_bundle_keep_their_verdict(tree, line, shape):
    assert _line(line, tree) == shape


@pytest.mark.parametrize(
    "line",
    [
        "cat content/a.md 2>&1 > out.txt",
        "cat content/a.md > out.txt",
        "cat content/a.md | head | sh",
        "cat content/a.md | head -n 5 | head",
        "cat content/a.md | xargs rm",
        "cat content/a.md | sh",
        "cat content/a.md | head -c 5",
        "cat content/a.md | head -n x",
        "cat content/a.md | head content/b.md",
        "cat content/a.md | head -n 5 2>&1",
        "cat content/a.md 2>&1 2>&1",
        "cat content/a.md 2>/dev/null",
        "cat content/a.md 2>&1 | less",
        "cat content/a.md || head",
        "cat content/a.md |& head",
        "cat content/a.md & head",
        "cat content/a.md2>&1",
        "cat content/a.md 2>&1 | head -30 &",
        "LC_ALL=C cat content/a.md | head",
        "cat $(echo content/a.md) | head",
        "cat 'content/a.md | head",
        "python -m chitragupta.draft dossier init content/x.md 2>&1 | head",
        "python -m chitragupta.corpus status | sh",
        "nl content/a.md | head",
        "ls -la ../ | head",
    ],
)
def test_a_line_with_anything_but_one_trailer_is_not_allowed(tree, line):
    decision = decide_all([Command(line)], READ, tree)
    assert decision.verdict != "allow", line


@pytest.mark.parametrize(
    "line, reason",
    [
        ("cat content/a.md ; rm x", "other_program"),
        ("cat content/a.md 2>&1 > out.txt", "not_plain"),
        ("cat content/a.md | xargs rm", "not_plain"),
        ("cat content/a.md | head | sh", "not_plain"),
    ],
)
def test_the_dangerous_shapes_keep_their_reason(tree, line, reason):
    assert _line(line, tree) == ("ask", reason)


@pytest.mark.parametrize(
    "line", ["grep -rn x content/drafts | head", "grep -rn x content/drafts 2>&1 | head -5"]
)
def test_a_recursive_search_with_a_trailer_allows(tree, line):
    assert _line(line, tree) == ("allow", "read_root")


def test_a_trailer_on_a_line_that_asks_keeps_the_not_plain_card(tree):
    decision = decide(Command("cat ../x.md | head"), READ, tree)
    assert _shape(decision) == ("ask", "not_plain")
    assert decision.grant is None


def test_a_trailer_never_turns_a_deny_into_anything_else(tree):
    tree.runtime_dir.mkdir(parents=True)
    line = f"cat {tree.runtime_dir.as_posix()}/server.json 2>&1 | head"
    assert _line(line, tree) == ("deny", "scope_file")


@pytest.mark.parametrize(
    "line",
    [
        "ls -R docs",
        "ls -R .",
        "ls -lR content/drafts docs",
        "grep -r x docs",
        "grep -r x .",
        "grep -r x",
        "ls -R",
        "grep -rx x content/drafts",
        "grep --recursive x content/drafts",
        "ls -R --color content",
        "grep -r x content/drafts -n",
    ],
)
def test_a_recursive_search_outside_the_search_roots_still_asks(tree, line):
    assert _line(line, tree) == ("ask", "read_outside"), line


@pytest.mark.parametrize("line", ["ls -lR content", "grep -r x content", "grep -R x content"])
def test_a_recursive_search_over_a_secret_still_asks(tree, line):
    (tree.content / "sub").mkdir()
    (tree.content / "sub" / ".env").write_text("KEY=x\n", encoding="utf-8")
    assert _line(line, tree) == ("ask", "read_outside")


@pytest.mark.parametrize("line", ["ls -lR content", "grep -r x content"])
def test_a_recursive_search_over_a_second_hard_link_still_asks(tree, line):
    target = tree.content / "a.md"
    target.write_text("a\n", encoding="utf-8")
    os.link(target, tree.content / "b.md")
    assert _line(line, tree) == ("ask", "read_outside")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
@pytest.mark.parametrize("line", ["ls -lR content/drafts", "grep -R x content/drafts"])
def test_a_recursive_search_through_a_link_out_of_the_project_still_asks(tree, tmp_path, line):
    (tmp_path / "outside").mkdir()
    os.symlink(tmp_path / "outside", tree.content / "drafts" / "out")
    assert _line(line, tree) == ("ask", "read_outside")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
@pytest.mark.parametrize("line", ["ls -lR content/drafts", "grep -r x content/drafts"])
def test_a_recursive_search_through_a_link_to_a_private_directory_denies(tree, line):
    tree.runtime_dir.mkdir(parents=True)
    os.symlink(tree.runtime_dir, tree.content / "drafts" / "up")
    assert _line(line, tree)[0] == "deny"


def test_a_tree_holding_more_entries_than_the_rule_walks_does_not_stay(tree, monkeypatch):
    assert reach.search_stays(tree.content.resolve(), tree)
    monkeypatch.setattr(opencode, "EXPANSION_LIMIT", 1)
    assert not reach.search_stays(tree.content.resolve(), tree)


def test_a_secret_file_named_by_a_recursive_search_denies(tree):
    (tree.content / ".env").write_text("KEY=x\n", encoding="utf-8")
    assert _line("grep -r x content/.env", tree) == ("deny", "secret_file")


@pytest.mark.parametrize(
    "line",
    [
        "ls -lx content",
        "ls -lL content",
        "ls -l-a content",
        "ls - content",
        "ls -la",
        'grep -n "a\\\\b" content/a.md',
        'grep -n "a\\nb" content/a.md',
        "grep -n 'a\\'b' content/a.md",
        "grep -n a\\|b content/a.md",
        'grep -n "a" content\\.md',
        "grep -in x content/a.md",
    ],
)
def test_a_widened_shape_still_refuses_its_neighbours(tree, line):
    assert _line(line, tree) != ("allow", "read_root"), line


@pytest.mark.parametrize(
    "line, read",
    [
        ("ls -la a", ("ls", ("a",))),
        ("grep -rnw x a", ("grep", ("a",))),
        ("grep -n 'a$' a", ("grep", ("a",))),
        ("ls -lR a b", ("ls", ("a", "b"))),
        ('grep -n "a\\|b" a', ("grep", ("a",))),
        ("grep -r -n x a", ("grep", ("a",))),
    ],
)
def test_read_line_reads_the_widened_shapes(line, read):
    assert lines.read_line(line) == read


@pytest.mark.parametrize(
    "line, bare",
    [
        ("cat a 2>&1 | head -30", "cat a"),
        ("cat a 2>&1", "cat a"),
        ("cat a | head", "cat a"),
        ("cat a |head -n 3", "cat a"),
        ("cat a\t2>&1\t|\ttail -n 3 ", "cat a"),
        ("cat a | tail -5", "cat a"),
        ("cat a", None),
        ("cat a | head -n", None),
        ("cat a | sort", None),
        ("| head", None),
        ("cat a\n| head", None),
    ],
)
def test_untrailed_strips_one_trailer(line, bare):
    assert spelling.untrailed(line) == bare


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
def test_ask_user_question_still_asks_in_the_shared_decide(layout, scope):
    assert _shape(decide(Tool("AskUserQuestion"), scope, layout)) == ("ask", "unknown_tool")


def test_ask_user_question_allows_only_from_claude_in_the_terminal(layout):
    question = [Tool("AskUserQuestion")]
    found = terminal.answer(question, "claude", {}, layout)
    assert (found.verdict, found.reason) == ("allow", "known_tool")
    assert terminal.answer([*question, Tool("X")], "claude", {}, layout).verdict == "ask"
    assert terminal.answer(question, "opencode", {}, layout).verdict == "pass"
