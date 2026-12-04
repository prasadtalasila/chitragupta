from chitragupta.core.policy.actions import Command, Tool, WriteFile
from chitragupta.core.policy.codex_calls import actions
from chitragupta.core.policy.opencode_calls import UNREADABLE_PATCH, Refused

PATCH = (
    "*** Begin Patch\n"
    "*** Add File: content/drafts/a/a.md\n"
    "+# A\n"
    "*** Update File: notes.md\n"
    "@@\n"
    "-a\n"
    "+b\n"
    "*** End Patch\n"
)


def test_bash_is_one_command():
    assert actions("Bash", {"command": "ls content"}) == (Command("ls content"),)


def test_bash_without_a_command_is_an_empty_one():
    assert actions("Bash", {}) == (Command(""),)


def test_apply_patch_is_a_write_per_header_path_in_order():
    assert actions("apply_patch", {"command": PATCH}) == (
        WriteFile("content/drafts/a/a.md"),
        WriteFile("notes.md"),
    )


def test_apply_patch_without_a_header_is_refused():
    assert actions("apply_patch", {"command": "no patch here"}) == Refused(UNREADABLE_PATCH)
    assert actions("apply_patch", {}) == Refused(UNREADABLE_PATCH)


def test_any_other_tool_is_named():
    assert actions("Foo", {}) == (Tool("Foo"),)
