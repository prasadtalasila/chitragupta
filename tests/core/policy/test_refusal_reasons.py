import pytest

from chitragupta.core.policy import cards, reach
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ


def _denied(line, layout):
    decision = decide(Command(line), READ, layout)
    assert decision.verdict == "deny", line
    return decision


@pytest.mark.parametrize(
    ("line", "word"),
    [
        ("cmp content/a.md content/b.md; echo cmp-exit $?", "$?"),
        ("for d in drafts dossiers; do ls content/$d; done", "content/$d"),
        ("python -m chitragupta.draft gate $(ls)", "$"),
        ('python3 -c "print({})"', "{}"),
        ("cd content && ls drafts/*", "drafts/*"),
    ],
)
def test_a_shell_expansion_is_refused_as_an_expansion_naming_the_word(layout, line, word):
    decision = _denied(line, layout)
    assert decision.reason == "expansion"
    assert f"`{word}`" in decision.message
    assert "webapp's own files" not in decision.message


def test_a_directory_above_a_private_one_is_refused_naming_it(layout):
    above = layout.runtime_dir.parent.parent.parent.as_posix()
    decision = _denied(f"ls {above}", layout)
    assert decision.reason == "above_private"
    assert decision.message == cards.message("above_private", above)
    assert above[: cards.SHOWN_WORD - 1] in decision.message
    assert "Name a path below it" in decision.message


def test_the_private_directory_itself_stays_a_scope_file_refusal(layout):
    decision = _denied(f"ls {layout.runtime_dir.parent.as_posix()}", layout)
    assert decision.reason == "scope_file"
    assert decision.message == cards.MESSAGES["scope_file"]


def test_the_first_offending_word_in_line_order_is_named(layout):
    above = layout.runtime_dir.parent.parent.parent.as_posix()
    assert reach.blocked_word(f"ls {above}; echo $X", layout) == ("above_private", above)
    assert reach.blocked_word(f"echo $X; ls {above}", layout) == ("expansion", "$X")


def test_a_long_word_is_cut_in_the_message(layout):
    word = "$" + "x" * 200
    decision = _denied(f"echo {word}", layout)
    shown = decision.message.split("`")[1]
    assert len(shown) == cards.SHOWN_WORD
    assert shown.endswith("…")


def test_a_backtick_in_the_word_cannot_break_the_message(layout):
    message = cards.message("expansion", "a`b")
    assert "`a'b`" in message


def test_names_above_still_answers_for_every_refused_word(layout):
    assert reach.names_above("echo $X", layout)
    assert reach.names_above(f"ls {layout.runtime_dir.parent.parent.as_posix()}", layout)
    assert not reach.names_above("ls content", layout)


@pytest.mark.parametrize(
    "line",
    [
        "cd content && find drafts -type l",
        "cd content && grep -rl x drafts",
        "cd /elsewhere/content && ls drafts/tutorials",
    ],
)
def test_a_line_that_moves_then_searches_or_names_a_relative_path_is_refused_as_moved(layout, line):
    decision = _denied(line, layout)
    assert decision.reason == "moved"
    assert "Drop the `cd`" in decision.message


def test_a_line_that_moves_and_names_a_private_folder_stays_a_scope_file_refusal(layout):
    name = layout.runtime_dir.name
    assert _denied(f"cd /elsewhere && ls {name}", layout).reason == "scope_file"


def test_a_literal_codex_segment_stays_a_scope_file_refusal(layout):
    assert _denied("cat x/.codex/auth.json", layout).reason == "scope_file"


def test_a_glob_that_could_match_codex_names_the_glob(layout):
    decision = _denied("cat x/.c*/auth.json", layout)
    assert decision.reason == "expansion"
    assert "`.c*`" in decision.message


def test_the_same_commands_without_the_cd_and_the_expansion_are_no_longer_refused(layout):
    for line in ("cmp content/a.md content/b.md", "find content/drafts -type l"):
        assert decide(Command(line), READ, layout).verdict != "deny", line
