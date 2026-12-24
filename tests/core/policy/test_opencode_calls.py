import json
import os
import shlex
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy import private
from chitragupta.core.policy.actions import (
    Command,
    Layout,
    Network,
    ReadFile,
    Search,
    Tool,
    WriteFile,
)
from chitragupta.core.policy import opencode_calls as oa
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.policy.several import decide_all
from tests.conftest import load_hook

ROOT = Path("/project").resolve()
FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads" / "opencode_serve"
patch_paths = load_hook("patch_paths")

PATCH = (
    "*** Begin Patch\n"
    "*** Add File: content/added.md\n"
    "+# Added\n"
    "*** Update File: content/notes.md\n"
    "@@\n"
    "-a\n"
    "+b\n"
    "*** Update File: content/specs/move-me.md\n"
    "*** Move to: content/moved.md\n"
    "*** Delete File: content/delete-me.md\n"
    "*** End Patch"
)


def test_a_bash_call_is_its_line():
    assert oa.actions("bash", {"command": "ls content", "description": "x"}, ROOT) == (
        Command("ls content"),
    )


@pytest.mark.parametrize("workdir", ["", str(ROOT), ".", None])
def test_a_bash_call_in_the_root_is_its_line(workdir):
    args = {"command": "ls", "workdir": workdir}
    assert oa.actions("bash", args, ROOT) == (Command("ls"),)


def test_a_bash_call_elsewhere_changes_directory_first():
    elsewhere = str(ROOT / "content" / "my drafts")
    found = oa.actions("bash", {"command": "ls", "workdir": elsewhere}, ROOT)
    assert found == (Command(f"cd {shlex.quote(elsewhere)} && ls"),)


def test_a_read_is_its_file():
    path = str(ROOT / "content" / "notes.md")
    assert oa.actions("read", {"filePath": path, "offset": 1}, ROOT) == (ReadFile(path),)


@pytest.mark.parametrize("tool", ["glob", "grep"])
def test_a_search_reads_its_directory(tool):
    path = str(ROOT / "content" / "drafts")
    found = oa.actions(tool, {"pattern": "**/*.md", "path": path, "include": "*.md"}, ROOT)
    assert found == (Search(path),)


@pytest.mark.parametrize("tool", ["glob", "grep"])
def test_a_search_with_no_directory_reads_the_root(tool):
    assert oa.actions(tool, {"pattern": "twin"}, ROOT) == (Search(str(ROOT)),)


@pytest.mark.parametrize(
    "pattern, reached",
    [
        ("../../secret/*.md", Path("content", "..", "..", "secret")),
        ("../*", Path("content", "..")),
    ],
)
def test_a_glob_whose_pattern_leaves_its_directory_reads_where_it_goes(pattern, reached):
    path = str(ROOT / "content")
    found = oa.actions("glob", {"pattern": pattern, "path": path}, ROOT)
    assert found == (Search(path), Search(os.path.normpath(ROOT / reached)))


def test_an_absolute_glob_pattern_reads_its_own_directory():
    outside = Path("/elsewhere").resolve()
    pattern = (outside / "*.json").as_posix()
    found = oa.actions("glob", {"pattern": pattern}, ROOT)
    assert found == (Search(str(ROOT)), Search(str(outside)))


@pytest.mark.parametrize("tool", ["write", "edit"])
def test_a_write_or_an_edit_writes_its_file(tool):
    path = str(ROOT / "content" / "new.md")
    args = {"filePath": path, "content": "x", "oldString": "a", "newString": "b"}
    assert oa.actions(tool, args, ROOT) == (WriteFile(path),)


def test_a_patch_writes_every_file_it_names_deletes_included():
    assert oa.actions("apply_patch", {"patchText": PATCH}, ROOT) == (
        WriteFile("content/added.md"),
        WriteFile("content/notes.md"),
        WriteFile("content/specs/move-me.md"),
        WriteFile("content/moved.md"),
        WriteFile("content/delete-me.md"),
    )


def test_a_patch_naming_a_file_twice_writes_it_once():
    text = "*** Begin Patch\n*** Update File: a.md\n*** Update File: a.md\r\n*** End Patch"
    assert oa.actions("apply_patch", {"patchText": text}, ROOT) == (WriteFile("a.md"),)


def test_a_header_quoted_in_a_hunk_is_content():
    text = "*** Begin Patch\n*** Add File: a.md\n+*** Add File: b.md\n*** End Patch"
    assert oa.actions("apply_patch", {"patchText": text}, ROOT) == (WriteFile("a.md"),)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "*** Begin Patch\n*** End Patch",
        "*** Add File: a.md",
        "*** Begin Patch\n*** Add File:   \n*** End Patch",
        None,
    ],
)
def test_an_unreadable_patch_is_refused(text):
    found = oa.actions("apply_patch", {"patchText": text}, ROOT)
    assert found == oa.Refused(oa.UNREADABLE_PATCH)


@pytest.mark.parametrize(
    "text",
    [
        PATCH,
        "*** Begin Patch\n*** Delete File: a.md\n*** End Patch",
        "*** Begin Patch\n*** Update File: a.md\n*** Move to: b.md\n*** End Patch",
        "*** Begin Patch\n*** Add File: a b.md\n+x\n*** Update File:  c.md \n*** End Patch",
    ],
)
def test_the_written_paths_agree_with_the_gates_reader(text):
    found = oa.actions("apply_patch", {"patchText": text}, ROOT)
    deleted = set(oa.deleted_paths(text))
    named = [action.path for action in found if action.path not in deleted]
    assert named == patch_paths.written_paths(text)


def test_the_recorded_patch_agrees_with_the_gates_reader():
    for line in (FIXTURES / "apply_patch.jsonl").read_text(encoding="utf-8").splitlines():
        message = json.loads(line)["msg"]
        part = (
            (message.get("properties") or {}).get("part") or {} if isinstance(message, dict) else {}
        )
        text = (part.get("state") or {}).get("input", {}).get("patchText")
        if part.get("tool") == "apply_patch" and text:
            found = oa.actions("apply_patch", {"patchText": text}, ROOT)
            assert [a.path for a in found] == [
                *patch_paths.written_paths(text),
                *oa.deleted_paths(text),
            ]
            return
    raise AssertionError("no apply_patch input recorded")


@pytest.mark.parametrize("tool", ["write", "edit", "apply_patch"])
def test_a_requests_patterns_add_the_paths_the_input_did_not_name(tool):
    args = {
        "filePath": "content/a.md",
        "patchText": "*** Begin Patch\n*** Add File: content/a.md\n",
    }
    found = oa.actions(tool, args, ROOT, patterns=["content/a.md", "./content/a.md", "../x.md"])
    assert found == (WriteFile("content/a.md"), WriteFile("../x.md"))


def test_a_requests_patterns_do_not_add_to_a_read():
    found = oa.actions("read", {"filePath": "a.md"}, ROOT, patterns=["../x.md"])
    assert found == (ReadFile("a.md"),)


def test_a_skill_is_the_skill_tool():
    assert oa.actions("skill", {"name": "survey-writer"}, ROOT) == (Tool("Skill"),)


@pytest.mark.parametrize(
    "name", ["customize-opencode", "Customize-OpenCode", " customize-opencode"]
)
def test_opencodes_own_skill_is_refused(name):
    assert oa.actions("skill", {"name": name}, ROOT) == oa.Refused(oa.OWN_SKILL)


def test_a_todo_list_is_the_todo_tool():
    assert oa.actions("todowrite", {"todos": []}, ROOT) == (Tool("TodoWrite"),)


def test_a_subagent_is_always_refused():
    assert oa.actions("task", {"prompt": "x"}, ROOT) == oa.Refused(oa.NO_SUBAGENT)


@pytest.mark.parametrize("tool", ["webfetch", "websearch"])
def test_the_network_tools_are_network(tool):
    assert oa.actions(tool, {"url": "https://example.org"}, ROOT) == (Network(tool),)


@pytest.mark.parametrize("tool", ["invalid", "question", "multiedit", "fake_mcp_tool", ""])
def test_any_other_tool_is_itself(tool):
    assert oa.actions(tool, {}, ROOT) == (Tool(tool),)


@pytest.mark.parametrize(
    "tool, args, expected",
    [
        ("bash", {"command": ["ls"]}, (Command(""),)),
        ("read", {"filePath": 7}, (ReadFile(""),)),
        ("write", {}, (WriteFile(""),)),
        ("glob", {"path": {"x": 1}, "pattern": 3}, (Search(str(ROOT)),)),
        ("skill", {"name": None}, (Tool("Skill"),)),
    ],
)
def test_a_field_that_is_not_text_is_read_as_empty(tool, args, expected):
    assert oa.actions(tool, args, ROOT) == expected


def test_arguments_that_are_not_an_object_are_read_as_empty():
    assert oa.actions("bash", ["ls"], ROOT) == (Command(""),)


@pytest.fixture
def layout(tmp_path):
    root = tmp_path / "project"
    (root / "content" / "drafts").mkdir(parents=True)
    home = tmp_path / "share" / "opencode" / "chitragupta-webapp"
    home.mkdir(parents=True)
    scope_dir = tmp_path / "chitragupta-webapp-k3j9x2"
    scope_dir.mkdir()
    return Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=scope_dir,
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
        home=tmp_path,
        opencode_home=home,
    )


@pytest.mark.parametrize("tool", ["glob", "grep"])
@pytest.mark.parametrize("path", ["~", "/", "../share", "{runtime}", "{runtime}/.."])
def test_a_search_at_or_above_a_private_directory_is_refused(layout, tool, path):
    args = {"pattern": "*", "path": path.format(runtime=layout.runtime_dir.as_posix())}
    found = oa.actions(tool, args, layout.root, layout=layout)
    assert found == oa.Refused(oa.SEARCH_REACHES)


@pytest.mark.parametrize("tool", ["glob", "grep"])
@pytest.mark.parametrize("path", [None, ".", "content"])
def test_a_search_of_the_project_reads_its_directory(layout, tool, path):
    args = {"pattern": "*"} if path is None else {"pattern": "*", "path": path}
    found = oa.actions(tool, args, layout.root, layout=layout)
    assert found == (Search(str(layout.root) if path is None else path),)


def test_a_glob_whose_pattern_climbs_above_a_private_directory_is_refused(layout):
    args = {"pattern": "../../**/auth.json", "path": "content/drafts"}
    assert oa.actions("glob", args, layout.root, layout=layout) == oa.Refused(oa.SEARCH_REACHES)


@pytest.mark.parametrize("tool", ["glob", "grep"])
def test_a_search_inside_the_project_that_reaches_nothing_private_reads_its_directory(layout, tool):
    args = {"pattern": "*.md", "path": "content/drafts"}
    assert oa.actions(tool, args, layout.root, layout=layout) == (Search("content/drafts"),)


def test_a_read_of_the_home_directory_is_not_a_search(layout):
    assert oa.actions("read", {"filePath": "~"}, layout.root, layout=layout) == (ReadFile("~"),)


@pytest.mark.parametrize(
    "pattern",
    [
        "*/../../.codex/**",
        "{a,../..}/x",
        "**/../x",
        "~/x",
        "$HOME/x",
        "/etc/*",
        "C:/x/*",
        "a\\..\\x",
        "{a,b}/*.md",
    ],
)
def test_a_glob_pattern_that_could_leave_its_directory_is_refused(layout, pattern):
    args = {"pattern": pattern, "path": "content/drafts"}
    assert oa.actions("glob", args, layout.root, layout=layout) == oa.Refused(oa.SEARCH_REACHES)


@pytest.mark.parametrize("include", ["../*", "*.{md,tex}", "$X", "/x/*"])
def test_a_grep_include_that_could_leave_its_directory_is_refused(layout, include):
    args = {"pattern": "a{2}$", "path": "content/drafts", "include": include}
    assert oa.actions("grep", args, layout.root, layout=layout) == oa.Refused(oa.SEARCH_REACHES)


def test_a_grep_pattern_is_a_regular_expression_not_a_path(layout):
    args = {"pattern": "\\d{3}$|../x", "path": "content/drafts", "include": "*.md"}
    found = oa.actions("grep", args, layout.root, layout=layout)
    assert found == (Search("content/drafts"),)


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_glob_reaching_a_planted_link_into_the_home_is_refused(layout, tmp_path):
    drafts = layout.content / "drafts"
    target = tmp_path / "elsewhere"
    target.mkdir()
    os.symlink(layout.opencode_home, target / "up")
    os.symlink(target, drafts / "lnk")
    args = {"pattern": "*/up", "path": "content/drafts"}
    assert oa.actions("glob", args, layout.root, layout=layout) == oa.Refused(oa.SEARCH_REACHES)


def test_a_benign_glob_keeps_its_answer(layout):
    (layout.content / "drafts" / "a.md").write_text("x", encoding="utf-8")
    args = {"pattern": "**/*.md", "path": "content/drafts"}
    assert oa.actions("glob", args, layout.root, layout=layout) == (Search("content/drafts"),)
    args = {"pattern": "**/*.md", "path": "content"}
    assert oa.actions("glob", args, layout.root, layout=layout) == (Search("content"),)


def test_a_search_reads_the_one_private_list(layout, tmp_path, monkeypatch):
    hidden = layout.content / "drafts" / "newly-private"
    hidden.mkdir()
    real = private.owned
    monkeypatch.setattr(private, "owned", lambda found: [*real(found), hidden])
    args = {"pattern": "x", "path": "content/drafts"}
    assert oa.actions("grep", args, layout.root, layout=layout) == oa.Refused(oa.SEARCH_REACHES)


@pytest.mark.parametrize("tool", ["glob", "grep"])
@pytest.mark.parametrize("scope", [READ, Scope("content/drafts/rag/survey.md"), TERMINAL])
def test_a_search_of_the_root_still_asks_once(layout, tool, scope):
    (layout.root / "config.toml").write_text("[llm]\n", encoding="utf-8")
    for args in ({"pattern": "*"}, {"pattern": "config.toml", "path": "."}, {"include": "*.toml"}):
        found = oa.actions(tool, args, layout.root, layout=layout)
        decision = decide_all(found, scope, layout)
        assert (decision.verdict, decision.reason) == ("ask", "read_outside")
        assert decision.answers == ("once", "deny")


@pytest.mark.parametrize("tool", ["glob", "grep"])
@pytest.mark.parametrize("path", ["content", ".opencode/skills", "content/drafts"])
def test_a_search_of_a_search_root_still_allows(layout, tool, path):
    found = oa.actions(tool, {"pattern": "*.md", "path": path}, layout.root, layout=layout)
    assert decide_all(found, READ, layout).verdict == "allow"


@pytest.mark.parametrize("tool", ["glob", "grep"])
@pytest.mark.parametrize("path", ["docs", ".claude/skills-common", "assets"])
def test_a_search_of_another_project_directory_still_asks(layout, tool, path):
    found = oa.actions(tool, {"pattern": "*.md", "path": path}, layout.root, layout=layout)
    assert decide_all(found, READ, layout).reason == "read_outside"


@pytest.mark.parametrize("tool", ["glob", "grep"])
@pytest.mark.parametrize("planted", [".env", "sub/.env.local", ".git/config", "lib/.git"])
def test_a_search_whose_tree_reaches_an_env_file_or_git_is_refused(layout, tool, planted):
    target = layout.content / "drafts" / planted
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("KEY=x\n", encoding="utf-8")
    args = {"pattern": "**/*", "path": "content/drafts"}
    assert oa.actions(tool, args, layout.root, layout=layout) == oa.Refused(oa.SEARCH_REACHES)


@pytest.mark.parametrize("tool", ["glob", "grep"])
def test_a_search_naming_a_git_directory_is_refused(layout, tool):
    (layout.content / ".git").mkdir()
    args = {"pattern": "*", "path": "content/.git"}
    assert oa.actions(tool, args, layout.root, layout=layout) == oa.Refused(oa.SEARCH_REACHES)


def test_an_opencode_read_of_an_env_file_denies(layout):
    (layout.root / ".env").write_text("KEY=x\n", encoding="utf-8")
    found = oa.actions("read", {"filePath": ".env"}, layout.root, layout=layout)
    decision = decide_all(found, READ, layout)
    assert (decision.verdict, decision.reason) == ("deny", "secret_file")


def _second(header):
    return (
        f"*** Begin Patch\n*** Add File: content/drafts/a.md\n+one\n{header}\n+two\n*** End Patch"
    )


@pytest.mark.parametrize(
    "header", ["  *** Add File: second.txt", "\t*** Add File: second.txt"], ids=["spaces", "tab"]
)
def test_a_header_codex_0_173_0_applies_when_indented_makes_the_patch_unreadable(header):
    found = oa.actions("apply_patch", {"patchText": _second(header)}, ROOT)
    assert found == oa.Refused(oa.UNREADABLE_PATCH)


@pytest.mark.parametrize(
    "header",
    ["*** Add File:second.txt", "*** Delete File:second.txt", "*** Update File:second.txt"],
)
def test_a_header_opencode_1_19_6_reads_without_a_space_makes_the_patch_unreadable(header):
    found = oa.actions("apply_patch", {"patchText": _second(header)}, ROOT)
    assert found == oa.Refused(oa.UNREADABLE_PATCH)


def test_a_move_opencode_1_19_6_reads_without_a_space_makes_the_patch_unreadable():
    text = "*** Begin Patch\n*** Update File: a.md\n*** Move to:b.md\n@@\n-a\n+b\n*** End Patch"
    assert oa.actions("apply_patch", {"patchText": text}, ROOT) == oa.Refused(oa.UNREADABLE_PATCH)


@pytest.mark.parametrize(
    "header",
    [
        "*** add file: second.txt",
        "***  Add File: second.txt",
        "***Add File: second.txt",
        " *** Delete File: second.txt",
        "*** UPDATE FILE: second.txt",
        " *** Move to: second.txt",
        "*** Add File second.txt",
    ],
)
def test_a_line_that_is_nearly_a_header_makes_the_patch_unreadable(header):
    found = oa.actions("apply_patch", {"patchText": _second(header)}, ROOT)
    assert found == oa.Refused(oa.UNREADABLE_PATCH)


@pytest.mark.parametrize(
    "line",
    [" ***", "-***", " ***bold italic***", " *** a rule with words ***", "+*** Add File: b.md"]
    + ["*** End of File", " *** Added files are listed below", " *** Move tomorrow"],
)
def test_a_markdown_rule_or_bold_line_leaves_the_patch_readable(line):
    text = f"*** Begin Patch\n*** Update File: content/drafts/a.md\n@@\n{line}\n+x\n*** End Patch"
    assert oa.actions("apply_patch", {"patchText": text}, ROOT) == (
        WriteFile("content/drafts/a.md"),
    )
