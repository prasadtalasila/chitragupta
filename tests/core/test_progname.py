import shlex

import pytest

import chitragupta.core.progname as progname


class TestProgFor:
    def test_module_form_when_not_a_console_script(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/usr/bin/python3", "-m"])
        assert progname.prog_for("draft") == "python -m chitragupta.draft"

    def test_console_script_name_is_used_when_it_is_one(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/venv/bin/chitragupta"])
        assert progname.prog_for("draft") == "chitragupta draft"

    def test_the_short_alias_reports_itself_not_the_long_name(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/venv/bin/cg"])
        assert progname.prog_for("review") == "cg review"

    def test_windows_exe_suffix_is_stripped(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/venv/Scripts/chitragupta.EXE"])
        assert progname.prog_for("draft") == "chitragupta draft"

    def test_no_layer_gives_the_bare_command(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/venv/bin/chitragupta"])
        assert progname.prog_for("") == "chitragupta"
        monkeypatch.setattr(progname.sys, "argv", ["/usr/bin/python3"])
        assert progname.prog_for("") == "python -m chitragupta"

    def test_a_lookalike_name_is_not_a_console_script(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/usr/local/bin/chitragupta-old"])
        assert progname.prog_for("draft") == "python -m chitragupta.draft"


class TestProgForCommand:
    def test_module_form_names_the_package_and_the_command(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/usr/bin/python3", "-m"])
        assert progname.prog_for_command("webapp") == "python -m chitragupta webapp"

    def test_console_script_form_matches_prog_for(self, monkeypatch):
        monkeypatch.setattr(progname.sys, "argv", ["/venv/bin/cg"])
        assert progname.prog_for_command("webapp") == "cg webapp"


WORDS = ["chitragupta", "review", "agenda", "content/drafts/a b;c$(x).md"]


def test_a_shell_line_parses_back_to_its_words_on_posix():
    assert shlex.split(progname.shell_line(WORDS, windows=False)) == WORDS


@pytest.mark.parametrize(
    "name",
    ["a&b.md", "a;b.md", "a $(x).md", "a%PATH%.md", "it's.md", 'a"b.md', "a|b.md", "a^b.md"],
)
def test_a_windows_line_with_any_shell_character_is_not_offered(name):
    assert progname.shell_line([*WORDS[:3], f"content/drafts/{name}"], windows=True) is None


@pytest.mark.parametrize(
    ("path", "line"),
    [
        (
            r"content\drafts\t\survey.md",
            r"chitragupta review agenda content\drafts\t\survey.md",
        ),
        (
            r"C:\Users\me\drafts\my survey.md",
            r'chitragupta review agenda "C:\Users\me\drafts\my survey.md"',
        ),
    ],
)
def test_a_plain_windows_line_is_offered_with_a_space_in_quotes(path, line):
    assert progname.shell_line([*WORDS[:3], path], windows=True) == line
