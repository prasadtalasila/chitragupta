import json
import os
import sys
import threading

import pytest

from chitragupta.core.policy import scope
from chitragupta.core.policy.scope import READ, UNRESTRICTED, Once, Scope

NONCE = "7f3c9a2e41d0b6e8"
WORDS = ["-m", "chitragupta.draft", "render", "a.md"]
ONCE = f"once {NONCE} {json.dumps(WORDS)}"


def _loaded(path, text):
    path.write_text(text, encoding="utf-8")
    return scope.load()


def test_unset_is_unrestricted(monkeypatch):
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    assert scope.load() == UNRESTRICTED
    assert scope.load().unrestricted


def test_a_missing_file_is_read(scope_file):
    loaded = scope.load()
    assert loaded == READ
    assert not loaded.unrestricted and loaded.once == ()


def test_an_unreadable_file_is_read(scope_file):
    scope_file.mkdir()
    assert scope.load() == READ


@pytest.mark.skipif(sys.platform == "win32", reason="no FIFO on Windows")
def test_a_fifo_is_read_without_blocking(scope_file):
    os.mkfifo(scope_file)
    loaded = []
    reader = threading.Thread(target=lambda: loaded.append(scope.load()), daemon=True)
    reader.start()
    reader.join(5)
    assert loaded == [READ]


def test_a_file_that_is_not_regular_when_opened_is_read(scope_file, monkeypatch):
    scope_file.write_text("draft:content/drafts/a.md\n", encoding="utf-8")
    monkeypatch.setattr(scope.stat, "S_ISREG", lambda mode: False)
    assert scope.load() == READ


@pytest.mark.skipif(sys.platform == "win32", reason="no device file on Windows")
def test_a_device_is_read(monkeypatch):
    monkeypatch.setenv(scope.VARIABLE, os.devnull)
    assert scope.load() == READ


def test_a_link_to_a_regular_file_is_loaded(scope_file, tmp_path):
    target = tmp_path / "target"
    target.write_text("draft:content/drafts/a.md\n", encoding="utf-8")
    try:
        os.symlink(target, scope_file)
    except OSError:
        pytest.skip("no symbolic link here")
    assert scope.load() == Scope(draft="content/drafts/a.md")


def test_a_file_that_is_not_utf8_is_read(scope_file):
    scope_file.write_bytes(b"\xff\xfe read")
    assert scope.load() == READ


def test_an_empty_variable_is_read(monkeypatch):
    monkeypatch.setenv(scope.VARIABLE, "")
    assert scope.load() == READ


@pytest.mark.parametrize("text", ["", "\n", "\n\n"])
def test_an_empty_file_is_read(scope_file, text):
    assert _loaded(scope_file, text) == READ


@pytest.mark.parametrize("text", ["read", "read\n"])
def test_read_is_read(scope_file, text):
    loaded = _loaded(scope_file, text)
    assert loaded == READ and loaded.once == ()


@pytest.mark.parametrize(
    "path", ["content/drafts/rag/survey.md", "content/drafts/a.md", "content/drafts/b/c/d.tex"]
)
def test_a_draft_under_content_drafts_is_its_scope(scope_file, path):
    assert _loaded(scope_file, f"draft:{path}\n") == Scope(draft=path)


@pytest.mark.parametrize(
    "line",
    [
        "Read",
        " read",
        "read ",
        "read\t",
        "write",
        "draft",
        "draft:",
        "draft content/drafts/a.md",
        "draft: content/drafts/a.md",
        "draft:/content/drafts/a.md",
        "draft:content/x.md",
        "draft:content/drafts",
        "draft:content/drafts/",
        "draft:content/drafts//a.md",
        "draft:content/drafts/../a.md",
        "draft:content/drafts/rag/../../../a.md",
        "draft:./content/drafts/a.md",
        "draft:content/drafts/./a.md",
        "draft:content\\drafts\\a.md",
        "draft:content/drafts/rag\\..\\..\\x",
        "draft:C:/content/drafts/a.md",
        "draft:content/drafts/a.txt",
        "draft:content/drafts/a",
        "draft:content/drafts/.md",
        "draft:content/drafts/a.MD",
        "draft:content/drafts/figures/a.tex",
        "draft:content/drafts/rag/figures/flow.tex",
        "unrestricted",
    ],
)
def test_any_other_first_line_is_read(scope_file, line):
    loaded = _loaded(scope_file, f"{line}\n{ONCE}\n")
    assert loaded == READ and loaded.once == ()


def test_a_one_shot_entry_is_parsed_with_the_file(scope_file):
    loaded = _loaded(scope_file, f"read\n{ONCE}\n")
    assert loaded == READ
    assert loaded.once == (Once(NONCE, tuple(WORDS)),)
    assert loaded.file == str(scope_file)


def test_several_one_shot_entries_follow_a_draft_scope(scope_file):
    other = "0123456789abcdef"
    text = f'draft:content/drafts/a.md\n{ONCE}\nonce {other} ["-m", "x"]\n'
    loaded = _loaded(scope_file, text)
    assert loaded == Scope(draft="content/drafts/a.md")
    assert [entry.nonce for entry in loaded.once] == [NONCE, other]


@pytest.mark.parametrize(
    "line",
    [
        "once",
        f"once {NONCE}",
        f"once {NONCE} ",
        f"once {NONCE.upper()} {json.dumps(WORDS)}",
        f"once {NONCE[:-1]} {json.dumps(WORDS)}",
        f"once {NONCE}0 {json.dumps(WORDS)}",
        f"once  {NONCE} {json.dumps(WORDS)}",
        f"twice {NONCE} {json.dumps(WORDS)}",
        f"once {NONCE} [",
        f'once {NONCE} ["-m",]',
        f"once {NONCE} {{}}",
        f'once {NONCE} "-m"',
        f"once {NONCE} []",
        f'once {NONCE} ["-m", 1]',
        f"once {NONCE} {json.dumps(WORDS)} x",
        "",
        "read",
    ],
)
def test_a_bad_later_line_makes_the_file_read_with_no_one_shot_entry(scope_file, line):
    loaded = _loaded(scope_file, f"draft:content/drafts/a.md\n{ONCE}\n{line}\n")
    assert loaded == READ and loaded.once == ()


def test_the_file_is_read_on_every_call(scope_file):
    assert _loaded(scope_file, "read\n") == READ
    assert _loaded(scope_file, "draft:content/drafts/a.md\n") == Scope(draft="content/drafts/a.md")
    scope_file.unlink()
    assert scope.load() == READ


def test_an_override_wins_over_the_variable_and_ends_with_its_block(scope_file):
    scope_file.write_text("read\n", encoding="utf-8")
    with scope.override(UNRESTRICTED):
        assert scope.load() == UNRESTRICTED
        with scope.override(READ):
            assert scope.load() == READ
        assert scope.load() == UNRESTRICTED
    assert scope.load() == READ


def test_an_override_wins_over_an_unset_variable(monkeypatch):
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    with scope.override(READ):
        assert scope.load() == READ
    assert scope.load() == UNRESTRICTED


def test_only_an_unrestricted_override_is_a_click(monkeypatch):
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    assert scope.load() == UNRESTRICTED
    assert not scope.clicked()
    with scope.override(UNRESTRICTED):
        assert scope.clicked()
        with scope.override(READ):
            assert not scope.clicked()


def test_run_calls_its_function_under_the_scope_and_restores_the_one_before(monkeypatch):
    monkeypatch.delenv(scope.VARIABLE, raising=False)

    def seen(*args, **kwargs):
        return scope.load(), args, kwargs

    assert scope.run(READ, seen, 1, two=2) == (READ, (1,), {"two": 2})
    assert scope.load() == UNRESTRICTED


def test_run_restores_the_scope_when_its_function_raises(monkeypatch):
    monkeypatch.delenv(scope.VARIABLE, raising=False)

    def refused():
        raise LookupError(scope.load())

    with pytest.raises(LookupError) as raised:
        scope.run(READ, refused)
    assert raised.value.args == (READ,)
    assert scope.load() == UNRESTRICTED


@pytest.mark.parametrize(
    "path", ["content/drafts/a.md", "content/drafts/rag/survey.md", "content/drafts/b/c/d.tex"]
)
def test_a_draft_path_has_no_problem(path):
    assert scope.draft_problem(path) is None


@pytest.mark.parametrize(
    "path, said",
    [
        ("content/x.md", "not a path under `content/drafts/`"),
        ("content/drafts", "not a path under `content/drafts/`"),
        ("content\\drafts\\a.md", "not a path under `content/drafts/`"),
        ("content/drafts/../a.md", "`..`"),
        ("content/drafts//a.md", "`..`"),
        ("content/drafts/rag/figures/flow.tex", "`figures/`"),
        ("content/drafts/a.txt", "`.md` or `.tex`"),
        ("content/drafts/.md", "`.md` or `.tex`"),
    ],
)
def test_a_path_that_cannot_be_a_bound_draft_says_why(path, said):
    problem = scope.draft_problem(path)
    assert problem and said in problem and path in problem
