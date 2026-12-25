import json
import os
import stat
import sys
from pathlib import Path

import pytest

from chitragupta.core.tokens import _session
from chitragupta.webapp.agent import _opencode_plugin_files, opencode_home

PERSON = """{
  // the person's own settings
  "$schema": "https://opencode.ai/config.json",
  "model": "anthropic/claude-x", /* a comment */
  "small_model": "local/small",
  "provider": {"local": {"options": {"baseURL": "http://127.0.0.1:9/v1", "apiKey": "{env:KEY}"}}},
  "enabled_providers": ["local", "anthropic",],
  "disabled_providers": [],
  "permission": {"bash": "allow"},
  "mcp": {"fake": {"type": "local", "command": ["fake"]}},
  "plugin": ["evil"],
  "share": "auto",
  "instructions": ["x.md"],
  "username": "a // not a comment, nor /* this */",
}
"""


@pytest.fixture
def person(tmp_path, monkeypatch):
    config = tmp_path / "person-config"
    data = tmp_path / "person-data"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    (config / "opencode").mkdir(parents=True)
    (data / "opencode").mkdir(parents=True)
    (config / "opencode" / "opencode.jsonc").write_text(PERSON, encoding="utf-8")
    (data / "opencode" / "auth.json").write_text('{"k": "person"}', encoding="utf-8")
    return config / "opencode", data / "opencode"


def _written(home):
    return json.loads((home.path / "config" / "opencode" / "opencode.json").read_text("utf-8"))


def test_the_home_is_under_the_persons_data_directory(person):
    assert opencode_home.home_path() == person[1] / "chitragupta-webapp"


def test_with_no_xdg_data_home_the_home_is_under_local_share(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", "")
    monkeypatch.setattr(opencode_home.Path, "home", lambda: tmp_path)
    expected = tmp_path / ".local" / "share" / "opencode" / "chitragupta-webapp"
    assert opencode_home.home_path() == expected


def test_the_config_keeps_only_the_model_keys_and_the_fixed_ones(person):
    home = opencode_home.prepare()
    written = _written(home)
    assert written == {
        "model": "anthropic/claude-x",
        "small_model": "local/small",
        "provider": {
            "local": {"options": {"baseURL": "http://127.0.0.1:9/v1", "apiKey": "{env:KEY}"}}
        },
        "enabled_providers": ["local", "anthropic"],
        "disabled_providers": [],
        **opencode_home.FIXED,
    }
    assert written["permission"] == {
        "*": "ask",
        "webfetch": "deny",
        "websearch": "deny",
        "question": "deny",
    }
    assert written["share"] == "disabled" and written["mcp"] == {}


def test_the_later_person_file_wins(person):
    (person[0] / "config.json").write_text('{"model": "old", "small_model": "s"}', "utf-8")
    written = opencode_home.config(opencode_home.read_person(person[0]))
    assert written["model"] == "anthropic/claude-x"
    assert written["small_model"] == "local/small"


def test_the_person_files_are_merged_key_by_key_as_opencode_merges_them(tmp_path):
    files = {
        "config.json": {
            "enabled_providers": ["alpha"],
            "provider": {"alpha": {"models": {"m1": {"name": "one"}}}, "kept": {"npm": "x"}},
            "model": "alpha/m1",
        },
        "opencode.json": {
            "enabled_providers": ["beta"],
            "provider": {"alpha": {"models": {"m1": {"name": "two"}, "m3": {}}}},
            "model": "alpha/m3",
        },
        "opencode.jsonc": {"provider": {"alpha": {"models": {"m4": {}}, "npm": {"a": 1}}}},
    }
    for name, data in files.items():
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
    assert opencode_home.read_person(tmp_path) == {
        "enabled_providers": ["beta"],
        "provider": {
            "alpha": {"models": {"m1": {"name": "two"}, "m3": {}, "m4": {}}, "npm": {"a": 1}},
            "kept": {"npm": "x"},
        },
        "model": "alpha/m3",
    }


def test_a_later_value_of_another_kind_replaces_the_earlier_one(tmp_path):
    (tmp_path / "config.json").write_text('{"provider": {"a": {"x": 1}}, "model": {"m": 1}}')
    (tmp_path / "opencode.json").write_text('{"provider": {"a": "off"}, "model": "b/c"}')
    assert opencode_home.read_person(tmp_path) == {"provider": {"a": "off"}, "model": "b/c"}


def test_an_unreadable_person_file_gives_no_copied_keys_and_a_notice(person, capsys):
    (person[0] / "opencode.jsonc").write_text("{ not json", encoding="utf-8")
    assert _written(opencode_home.prepare()) == opencode_home.FIXED
    err = capsys.readouterr().err
    assert "opencode.jsonc" in err and "#" not in err


def test_a_person_file_that_is_not_an_object_gives_no_keys(person, capsys):
    (person[0] / "opencode.jsonc").write_text("[1, 2]", encoding="utf-8")
    assert opencode_home.read_person(person[0]) == {}
    assert "opencode.jsonc" in capsys.readouterr().err


def test_no_person_config_gives_the_fixed_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "nothing"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert _written(opencode_home.prepare()) == opencode_home.FIXED


@pytest.mark.parametrize(
    "text, expected",
    [
        ('{"a": 1,}', {"a": 1}),
        ('{"a": [1, 2 , ] , }', {"a": [1, 2]}),
        ('{"a": "x,}"}', {"a": "x,}"}),
        ('{"a": "\\"//"} // c', {"a": '"//'}),
        ('{/* a */"a": 1 /* b\n */}', {"a": 1}),
        ('{"a": "/* x */"}', {"a": "/* x */"}),
        ('{"a": 1} /* unclosed', {"a": 1}),
    ],
)
def test_jsonc_comments_and_trailing_commas_are_stripped_outside_strings(text, expected):
    assert json.loads(opencode_home.strip_jsonc(text)) == expected


@pytest.mark.skipif(os.name == "nt", reason="POSIX modes")
def test_the_home_and_its_directories_are_private(person):
    home = opencode_home.prepare()
    for path in (home.path, home.path / "config", home.path / "data", home.path / "state"):
        assert stat.S_IMODE(path.stat().st_mode) == 0o700, path


def test_the_plugin_is_copied_into_the_config_directory(person):
    home = opencode_home.prepare()
    plugin = home.path / "config" / "opencode" / "plugins" / "chitragupta-webapp.js"
    assert plugin.read_bytes() == _opencode_plugin_files.PLUGIN.read_bytes()


def test_the_files_are_rewritten_only_when_their_bytes_differ(person):
    home = opencode_home.prepare()
    config = home.path / "config" / "opencode" / "opencode.json"
    plugin = home.path / "config" / "opencode" / "plugins" / "chitragupta-webapp.js"
    before = (config.stat().st_ino, plugin.stat().st_ino)
    opencode_home.prepare()
    assert (config.stat().st_ino, plugin.stat().st_ino) == before
    config.write_text("{}", encoding="utf-8")
    plugin.write_text("changed", encoding="utf-8")
    opencode_home.prepare()
    assert _written(home) == opencode_home.config(opencode_home.read_person(person[0]))
    assert plugin.read_bytes() == _opencode_plugin_files.PLUGIN.read_bytes()


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_auth_is_a_link_to_the_persons(person):
    home = opencode_home.prepare()
    auth = home.path / "data" / "opencode" / "auth.json"
    assert auth.is_symlink() and auth.resolve() == (person[1] / "auth.json").resolve()
    assert opencode_home.settle(home) is None


def test_a_copied_login_that_changed_goes_back(person, monkeypatch):
    def refuse(*_args, **_kwargs):
        raise OSError("no links here")

    monkeypatch.setattr(opencode_home.os, "symlink", refuse)
    home = opencode_home.prepare()
    auth = home.path / "data" / "opencode" / "auth.json"
    auth.write_text('{"k": "refreshed"}', encoding="utf-8")
    assert opencode_home.settle(home) is None
    assert (person[1] / "auth.json").read_text(encoding="utf-8") == '{"k": "refreshed"}'


def _refuse_links(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise OSError("no links here")

    monkeypatch.setattr(opencode_home.os, "symlink", refuse)


def test_a_first_login_made_in_the_webapp_reaches_a_person_who_had_none(person, monkeypatch):
    (person[1] / "auth.json").unlink()
    _refuse_links(monkeypatch)
    home = opencode_home.prepare()
    auth = home.path / "data" / "opencode" / "auth.json"
    assert not auth.exists()
    auth.write_text('{"k": "new"}', encoding="utf-8")
    assert opencode_home.settle(home) is None
    assert (person[1] / "auth.json").read_text(encoding="utf-8") == '{"k": "new"}'


def test_a_login_the_person_deleted_is_never_copied_back(person, monkeypatch):
    _refuse_links(monkeypatch)
    home = opencode_home.prepare()
    auth = home.path / "data" / "opencode" / "auth.json"
    (person[1] / "auth.json").unlink()
    assert opencode_home.settle(home) is None
    assert not auth.exists() and not (person[1] / "auth.json").exists()
    opencode_home.prepare()
    assert opencode_home.settle(home) is None
    assert not auth.exists() and not (person[1] / "auth.json").exists()


def test_a_login_deleted_while_the_server_was_down_is_removed_at_the_next_start(
    person, monkeypatch
):
    _refuse_links(monkeypatch)
    home = opencode_home.prepare()
    auth = home.path / "data" / "opencode" / "auth.json"
    (person[1] / "auth.json").unlink()
    opencode_home._auth_link.link(auth.parent, person[1])
    assert not auth.exists()
    assert opencode_home.settle(home) is None
    assert not (person[1] / "auth.json").exists()


def test_both_logins_changed_keeps_the_persons_and_names_opencode(person, monkeypatch, capsys):
    monkeypatch.setattr(opencode_home.os, "symlink", lambda *_: (_ for _ in ()).throw(OSError()))
    home = opencode_home.prepare()
    (home.path / "data" / "opencode" / "auth.json").write_text("webapp", encoding="utf-8")
    (person[1] / "auth.json").write_text("terminal", encoding="utf-8")
    message = opencode_home.settle(home)
    assert "OpenCode login" in message and "OpenCode login" in capsys.readouterr().err


def test_the_environment_moves_the_xdg_directories_and_drops_opencodes_own(person):
    home = opencode_home.prepare()
    base = {
        "PATH": "/bin",
        "XDG_CACHE_HOME": "/cache",
        "OPENCODE_CONFIG": "/evil.json",
        "OPENCODE_CONFIG_CONTENT": "{}",
        "OPENCODE_PERMISSION": "{}",
    }
    env = opencode_home.environment(home, base)
    assert env == {
        "PATH": "/bin",
        "XDG_CACHE_HOME": "/cache",
        "XDG_CONFIG_HOME": str(home.path / "config"),
        "XDG_DATA_HOME": str(home.path / "data"),
        "XDG_STATE_HOME": str(home.path / "state"),
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
    }


def test_the_resume_command_names_the_homes_data_directory():
    home = opencode_home.Home(Path("/h/chitragupta-webapp"), Path("/h"))
    assert opencode_home.data_home(home) == Path("/h/chitragupta-webapp/data")


def test_a_webapp_agents_token_mark_reads_the_database_of_the_home_its_server_uses(
    person, tmp_path
):
    scope = tmp_path / "chitragupta-webapp-x" / "scope-0123456789abcdef"
    scope.parent.mkdir()
    scope.write_text("", encoding="utf-8")
    home = opencode_home.Home(opencode_home.home_path(), person[1])
    served = opencode_home.environment(home, os.environ)
    shell = {**os.environ, "CHITRAGUPTA_WRITE_SCOPE_FILE": str(scope)}
    expected = opencode_home.data_home(home) / "opencode" / "opencode.db"
    assert _session._opencode_db(shell) == expected
    assert _session._opencode_db({**served, "CHITRAGUPTA_WRITE_SCOPE_FILE": str(scope)}) == expected
