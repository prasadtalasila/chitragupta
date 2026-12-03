import pytest

from chitragupta.core.policy import sequence


@pytest.mark.parametrize(
    "line, parts",
    [
        ("ls a; ls b", ("ls a", "ls b")),
        ("ls a && cat b ;ls c", ("ls a", "cat b", "ls c")),
        ("echo 'a;b' ; echo \"c && d\"", ("echo 'a;b'", 'echo "c && d"')),
        (r"echo a\;b; ls", (r"echo a\;b", "ls")),
    ],
)
def test_a_sequence_gives_each_plain_command_split_at_semicolons_and_double_ampersands(line, parts):
    assert sequence.split(line) == parts


@pytest.mark.parametrize(
    "line",
    [
        "ls a",
        "ls a;",
        "; ls a",
        "ls a;; ls b",
        "ls a || ls b",
        "ls a | cat",
        "ls a & ls b",
        "ls a; ls b > c",
        "ls a; echo $(id)",
        "ls a;\nls b",
        "ls a; X=1 ls b",
        "ls 'a; ls b",
    ],
)
def test_a_line_with_any_other_operator_or_an_unplain_part_is_no_sequence(line):
    assert sequence.split(line) is None


@pytest.mark.parametrize(
    "line",
    [
        "cd /; ls content",
        "ls a && pushd ..",
        "export X=1; ls a",
        "source env.sh; ls a",
        ". env.sh; ls a",
        "alias ls=rm; ls a",
        "set -x; ls a",
        "/usr/bin/cd ..; ls a",
    ],
)
def test_a_line_with_a_command_that_changes_the_shell_for_the_next_is_no_sequence(line):
    assert sequence.split(line) is None
