import json
import os
import sys

import pytest

from chitragupta.core.policy import scope, terminal
from chitragupta.webapp.agent import scope_files
from chitragupta.webapp.agent.scope_files import ScopeDirectory

WORDS = ["-m", "chitragupta.review", "coverage", "a b.md", "--write"]


@pytest.fixture
def directory(tmp_path):
    return ScopeDirectory(tmp_path)


def test_a_new_scope_file_reads_read_and_lives_in_its_own_directory(directory, tmp_path):
    scope_file = directory.new_file()
    assert directory.path.parent == tmp_path
    assert directory.path.name.startswith(scope_files.PREFIX)
    assert scope_file.path.parent == directory.path
    assert scope_file.path.name.startswith("scope-") and len(scope_file.path.name) == 22
    assert scope_file.path.read_bytes() == b"read\n"
    assert scope_file.scope == scope.READ


def test_a_one_shot_entry_is_written_in_the_guards_format(directory):
    scope_file = directory.new_file()
    nonce = scope_file.add_once(WORDS)
    text = scope_file.path.read_bytes().decode("utf-8")
    assert text == f"read\nonce {nonce} {json.dumps(WORDS)}\n"
    assert "\r" not in text
    loaded = scope.parse(text, str(scope_file.path))
    assert [(entry.nonce, entry.words) for entry in loaded.once] == [(nonce, tuple(WORDS))]
    assert scope_file.scope.once == loaded.once


def test_removing_an_entry_removes_its_marker_too(directory):
    scope_file = directory.new_file()
    nonce = scope_file.add_once(WORDS)
    marker = scope_file.path.with_name(f"{scope_file.path.name}.used-{nonce}")
    marker.write_text("", encoding="utf-8")
    scope_file.remove_once(nonce)
    scope_file.remove_once(nonce)
    assert scope_file.path.read_text(encoding="utf-8") == "read\n"
    assert not marker.exists()


def test_reset_and_delete_drop_every_entry_and_marker(directory):
    scope_file = directory.new_file()
    scope_file.first = "draft:content/drafts/a.md"
    markers = []
    for _ in range(2):
        nonce = scope_file.add_once(WORDS)
        markers.append(scope_file.path.with_name(f"{scope_file.path.name}.used-{nonce}"))
        markers[-1].write_text("", encoding="utf-8")
    scope_file.reset()
    assert scope_file.path.read_text(encoding="utf-8") == "read\n"
    assert not any(marker.exists() for marker in markers)
    nonce = scope_file.add_once(WORDS)
    marker = scope_file.path.with_name(f"{scope_file.path.name}.used-{nonce}")
    marker.write_text("", encoding="utf-8")
    scope_file.delete()
    assert sorted(directory.path.iterdir()) == []


def test_an_entry_that_cannot_be_written_is_not_kept(directory, monkeypatch):
    scope_file = directory.new_file()

    def refuse(*_args, **_kwargs):
        raise PermissionError("no")

    monkeypatch.setattr(scope_files.os, "replace", refuse)
    with pytest.raises(PermissionError):
        scope_file.add_once(WORDS)
    monkeypatch.undo()
    assert scope_file.text == "read\n"
    assert sorted(path.name for path in directory.path.iterdir()) == [scope_file.path.name]


def test_remove_deletes_the_directory_and_everything_in_it(directory):
    directory.new_file().add_once(WORDS)
    directory.remove()
    directory.remove()
    assert not directory.path.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")
def test_the_directory_is_0700_and_each_file_0600(directory):
    scope_file = directory.new_file()
    scope_file.add_once(WORDS)
    assert os.stat(directory.path).st_mode & 0o777 == 0o700
    assert os.stat(scope_file.path).st_mode & 0o777 == 0o600


def test_binding_rewrites_line_one_and_keeps_the_one_shot_entries(directory):
    scope_file = directory.new_file()
    nonce = scope_file.add_once(WORDS)
    scope_file.bind("content/drafts/a.md")
    text = scope_file.path.read_text(encoding="utf-8")
    assert text == f"draft:content/drafts/a.md\nonce {nonce} {json.dumps(WORDS)}\n"
    assert scope_file.scope.draft == "content/drafts/a.md"
    scope_file.bind(None)
    assert scope_file.path.read_text(encoding="utf-8").startswith("read\n")


def test_a_bind_that_cannot_be_written_changes_nothing(directory, monkeypatch):
    scope_file = directory.new_file()

    def refuse(_path, _text):
        raise PermissionError("no")

    monkeypatch.setattr(scope_files, "write_private", refuse)
    with pytest.raises(PermissionError):
        scope_file.bind("content/drafts/a.md")
    assert scope_file.first == "read"
    assert scope_file.path.read_text(encoding="utf-8") == "read\n"


def test_no_scope_file_parses_as_terminal(directory):
    scope_file = directory.new_file()
    texts = [scope_file.text]
    scope_file.add_once(WORDS)
    texts.append(scope_file.text)
    scope_file.bind("content/drafts/a/a.md")
    texts.append(scope_file.text)
    scope_file.remove_once(next(iter(scope_file._once)))
    texts.append(scope_file.text)
    assert all(not scope.parse(text).terminal for text in texts)


def test_prefix_is_the_terminal_policys():
    assert terminal.WEBAPP_DIR_PREFIX == "chitragupta-webapp-"
    assert scope_files.PREFIX == terminal.WEBAPP_DIR_PREFIX


def test_a_new_scope_file_is_one_the_terminal_policy_knows(directory):
    made = directory.new_file()
    assert terminal.scope_file_name(made.path.name)
    assert terminal.in_webapp({scope.VARIABLE: str(made.path)}) == str(made.path)
