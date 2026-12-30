import ast
import re

import pytest

from chitragupta.core.policy import lines
from chitragupta.core.policy.line_reader import (
    PATH_WORDS,
    WHOLE_WORDS,
    Line,
    commands,
    read,
)
from tests.conftest import REPO_ROOT

POLICY = REPO_ROOT / "chitragupta" / "core" / "policy"
OWNER = "line_reader.py"

RULE = """
Cut a line into words through one of the cuts chitragupta/core/policy/line_reader.py names: each
says which rules it is for, and a rule given another's cut lets through lines it refuses today.
"""


def _cuts_words(pattern):
    whole = re.fullmatch(r"\[(?!\^)((?:\\.|[^\]\\])+)\]\+?", pattern, re.DOTALL)
    return whole is not None and all(mark in whole.group(1) for mark in (r"\s", ";", "&", "|"))


def _cuts(source):
    return [
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and _cuts_words(node.value)
    ]


def test_only_the_line_reader_says_where_a_line_is_cut_into_words():
    found = {p.name: _cuts(p.read_text(encoding="utf-8")) for p in POLICY.glob("*.py")}
    assert len(found.pop(OWNER)) > 1
    assert {name: cuts for name, cuts in found.items() if cuts} == {}, RULE


def test_only_the_line_reader_spells_the_set_that_opens_a_glob():
    spelled = {p.name for p in POLICY.glob("*.py") if '"*?[{"' in p.read_text(encoding="utf-8")}
    assert spelled == {OWNER}


@pytest.mark.parametrize(
    ("pattern", "cuts"),
    [
        (r"[\s;&|()<>]+", True),
        (r"[\s;&|()<>`'\"=]", True),
        (r"[|&;\s]+", True),
        (r"[^\s;&|]+", False),
        (r"[/\\]+", False),
        (r"(?:^|[\s;&|])\(", False),
    ],
)
def test_a_word_cut_is_told_from_another_pattern(pattern, cuts):
    assert bool(_cuts(f"x = re.compile({pattern!r})")) is cuts


READ_AGAIN = """
Ask line_reader.read(line) for a line's spellings and programs, so every rule that refuses reads
the same ones.
"""


def test_no_rule_reads_a_line_for_itself():
    asked = re.compile(r"\blines\.(?:spellings|programs)\(")
    found = {p.name for p in POLICY.glob("*.py") if asked.search(p.read_text(encoding="utf-8"))}
    assert found == {OWNER}, READ_AGAIN


def test_a_line_is_read_once(monkeypatch):
    asked = []
    real = lines.spellings
    monkeypatch.setattr(lines, "spellings", lambda text: asked.append(text) or real(text))
    line = "cat 'read once'"
    for _ in range(3):
        assert read(line).spellings == tuple(real(line))
    assert asked == [line]


def test_what_a_line_hands_out_cannot_be_changed():
    found = Line("env sh -c 'rg x docs'")
    assert found.programs == (("rg", ("x", "docs")),)
    assert isinstance(found.spellings, tuple)


@pytest.mark.parametrize(
    ("cut", "words"),
    [(WHOLE_WORDS, ["a", "b=`c`", "a", "b=`c`"]), (PATH_WORDS, ["a", "b", "c"] * 2)],
)
def test_words_are_cut_from_every_spelling(cut, words):
    line = Line("a; b=`c`")
    assert list(line.words(cut)) == [*words, *words[: len(words) // 2]]


@pytest.mark.parametrize(
    ("line", "parts"),
    [
        ("a; b && c || d | e & f", ["a", " b ", " c ", " d ", " e ", " f"]),
        ("a\nb\r\nc", ["a", "b", "", "c"]),
        ("a \\\n b \\\r\n c", ["a  b  c"]),
        ("a $(b) `c` (d)", ["a $(b) `c` (d)"]),
    ],
)
def test_a_line_is_cut_into_commands_for_the_terminal_rule(line, parts):
    assert commands(line) == parts
