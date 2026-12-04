import pytest

from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import TERMINAL

PY = "python -m chitragupta"


@pytest.mark.parametrize("path", ["content/drafts/a/a.md", "content/drafts/b/b.tex"])
def test_write_to_any_drafts_own_file_is_allowed(layout, path):
    assert decide(WriteFile(path), TERMINAL, layout).verdict == "allow"


def test_write_outside_drafts_asks(layout):
    decision = decide(WriteFile("notes.md"), TERMINAL, layout)
    assert (decision.verdict, decision.reason, decision.bind) == ("ask", "outside_scope", None)
    assert decision.grant == ("write", str((layout.root / "notes.md").resolve()))


def test_write_to_bib_is_denied(layout):
    assert decide(WriteFile("refs.bib"), TERMINAL, layout).verdict == "deny"


def test_a_non_draft_file_beside_a_draft_asks(layout):
    decision = decide(WriteFile("content/drafts/a/notes.txt"), TERMINAL, layout)
    assert (decision.verdict, decision.bind) == ("ask", None)


def test_draft_command_naming_a_draft_is_allowed(layout):
    line = f"{PY}.review coverage content/drafts/a/a.md"
    assert decide(Command(line), TERMINAL, layout).verdict == "allow"


def test_draft_command_with_a_path_outside_the_draft_asks(layout):
    line = f"{PY}.draft references content/drafts/a/a.md ../x.md"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


def test_a_draft_command_without_a_draft_asks(layout):
    assert decide(Command(f"{PY}.draft references"), TERMINAL, layout).verdict == "ask"


def test_a_figures_command_in_any_drafts_figures_is_allowed(layout):
    line = f"{PY}.figure new content/drafts/a/figures/f"
    assert decide(Command(line), TERMINAL, layout).verdict == "allow"


@pytest.mark.parametrize("path", ["content/other/figures/f", "content/drafts/a/f", "f"])
def test_a_figures_command_outside_a_drafts_figures_asks(layout, path):
    assert decide(Command(f"{PY}.figure new {path}"), TERMINAL, layout).verdict == "ask"


def test_a_figures_command_with_a_path_outside_the_figures_asks(layout):
    line = f"{PY}.figure new content/drafts/a/figures/f ../x.tex"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"


def test_write_flag_still_asks(layout):
    line = f"{PY}.review coverage content/drafts/a/a.md --write ../x.md"
    decision = decide(Command(line), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("ask", "write_flag")
    assert decision.bind is None


def test_a_write_flag_on_the_named_draft_is_allowed(layout):
    line = f"{PY}.review coverage content/drafts/a/a.md --write"
    assert decide(Command(line), TERMINAL, layout).verdict == "allow"


def test_an_accepting_flag_asks_every_time(layout):
    line = f"{PY}.review agenda content/drafts/a/a.md --acc"
    decision = decide(Command(line), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("ask", "every_time")


def test_sign_off_asks(layout):
    decision = decide(Command(f"{PY}.draft spec sign content/drafts/book"), TERMINAL, layout)
    assert (decision.verdict, decision.reason) == ("ask", "sign_off")


def test_terminal_decisions_never_bind(layout):
    lines = [
        Command(f"{PY}.review agenda content/drafts/a/a.md --acc"),
        Command(f"{PY}.draft spec sign content/drafts/book"),
        Command(f"{PY}.review coverage content/drafts/a/a.md --write ../x.md"),
        Command(f"{PY}.draft references content/drafts/a/a.md ../x.md"),
        WriteFile("notes.md"),
        WriteFile("content/drafts/a/notes.txt"),
    ]
    decisions = [decide(action, TERMINAL, layout) for action in lines]
    assert {d.verdict for d in decisions} == {"ask"}
    assert all(d.bind is None for d in decisions)


def test_a_log_write_with_a_figures_shaped_word_does_not_allow(layout):
    line = f"{PY}.draft retrieve search content/drafts/a/figures/x --log content/drafts/a/a.md"
    assert decide(Command(line), TERMINAL, layout).verdict == "ask"
