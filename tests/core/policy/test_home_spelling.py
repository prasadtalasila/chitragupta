from pathlib import PurePosixPath, PureWindowsPath

import pytest

from chitragupta.core.policy import rejudged, spelling
from chitragupta.core.policy.actions import Decision

HOME = PurePosixPath("/h")


@pytest.mark.parametrize(
    "line, spelled",
    [
        ("cat ~/a", "cat /h/a"),
        ("cat ~/a ~/b", "cat /h/a /h/b"),
        ("cat\t~/a", "cat\t/h/a"),
        ("cat '~/a' ~/b", "cat '~/a' /h/b"),
        ('cat "x ~/a"', None),
        ("cat \\~/a", None),
        ("cat ~", None),
        ("cat a~/b", None),
        ("cat \\ ~/a", None),
        ("cat \\' ~/a", "cat \\' /h/a"),
        ('cat \\" ~/a', 'cat \\" /h/a'),
    ],
)
def test_home_expanded_replaces_only_a_word_leading_tilde(line, spelled):
    assert spelling.home_expanded(line, HOME) == spelled
    assert spelling.home_expanded(line, None) is None


@pytest.mark.parametrize(
    "home",
    [PurePosixPath("/h/RUNNER~1"), PurePosixPath("/h/my home"), PureWindowsPath("C:/Users/x")],
)
def test_a_home_that_is_not_a_bare_word_is_not_expanded(home):
    assert spelling.home_expanded("cat ~/a", home) is None


@pytest.mark.parametrize("verdict, kept", [("allow", True), ("deny", True), ("ask", False)])
def test_home_spelled_keeps_only_an_allow_or_a_deny(verdict, kept):
    judged = []

    def judge(line):
        judged.append(line)
        return Decision(verdict, "read_root")

    found = rejudged.home_spelled("cat ~/a", HOME, judge)
    assert judged == ["cat /h/a"]
    assert (found is not None) == kept


def test_home_spelled_judges_nothing_without_a_home_word():
    def judge(line):
        raise AssertionError(line)

    assert rejudged.home_spelled("cat a", HOME, judge) is None
