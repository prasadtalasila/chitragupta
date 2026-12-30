import ast
import re

import pytest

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
