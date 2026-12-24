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


def test_a_header_codex_0_173_0_applies_when_indented_is_refused():
    text = PATCH.replace("*** Update File: notes.md", "  *** Update File: notes.md")
    assert actions("apply_patch", {"command": text}) == Refused(UNREADABLE_PATCH)


def test_a_markdown_rule_in_a_hunk_stays_a_write():
    text = PATCH.replace("-a\n", " ***\n-a\n")
    assert actions("apply_patch", {"command": text}) == (
        WriteFile("content/drafts/a/a.md"),
        WriteFile("notes.md"),
    )
