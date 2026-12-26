import datetime
import hashlib
import os
import stat
import sys
import tomllib
from pathlib import Path

import pytest

from chitragupta.core.refusals import UsageRefused
from chitragupta.webapp.agent import _auth_link, codex_home

PERSON = """
model = "gpt-5.5"
model_provider = "local"
model_reasoning_effort = "high"
approvals_reviewer = "auto_review"
approval_policy = "never"
sandbox_mode = "danger-full-access"
web_search = "live"
profile = "work"
notify = ["say", "done"]

[model_providers.local]
name = "Local"
base_url = "http://127.0.0.1:9/v1"
env_key = "LOCAL_KEY"
wire_api = "responses"
http_headers = { "X-Team" = "a\\"b" }

[profiles.work]
model = "gpt-6.2-sol"
service_tier = "flex"
approval_policy = "on-request"
sandbox_mode = "workspace-write"

[profiles.other]
model = "unused"

[mcp_servers.fake]
command = "fake-mcp"

[features]
multi_agent_v2 = true
goals = true

[projects."{root}"]
trust_level = "trusted"
extra = "dropped"

[projects."/elsewhere"]
trust_level = "trusted"

[hooks.state."{hooks}:post_tool_use:0:0"]
trusted_hash = "sha256:abc"
enabled = false

[hooks.state."/elsewhere/.codex/hooks.json:post_tool_use:0:0"]
trusted_hash = "sha256:def"
"""


@pytest.fixture
def root(tmp_path):
    found = tmp_path / "project"
    found.mkdir()
    return found.resolve()


@pytest.fixture
def person(tmp_path, root, monkeypatch):
    found = tmp_path / "person-codex"
    found.mkdir()
    hooks = root / ".codex" / "hooks.json"
    text = PERSON.replace("{root}", str(root).replace("\\", "\\\\"))
    (found / "config.toml").write_text(
        text.replace("{hooks}", str(hooks).replace("\\", "\\\\")), encoding="utf-8"
    )
    (found / "auth.json").write_text('{"token": "person"}', encoding="utf-8")
    (found / "rules").mkdir()
    (found / "rules" / "default.rules").write_text("prefix_rule()", encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(found))
    return found


def _written(home):
    return tomllib.loads((home.path / "config.toml").read_text(encoding="utf-8"))


def test_the_person_home_is_codex_home_else_dot_codex(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "x"))
    assert codex_home.person_home() == tmp_path / "x"
    monkeypatch.delenv("CODEX_HOME")
    monkeypatch.setattr(codex_home.Path, "home", classmethod(lambda cls: tmp_path / "me"))
    assert codex_home.person_home() == tmp_path / "me" / ".codex"


def test_the_home_is_named_for_the_resolved_root(person, root):
    digest = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16]
    expected = person / "chitragupta-webapp" / digest
    assert codex_home.home_path(root, person) == expected
    assert codex_home.home_path(root / "x" / "..", person) == expected


def test_the_config_keeps_the_model_keys_and_the_active_profile(person, root):
    written = _written(codex_home.prepare(root))
    assert written["model"] == "gpt-6.2-sol"
    assert written["service_tier"] == "flex"
    assert written["model_provider"] == "local"
    assert written["model_reasoning_effort"] == "high"
    assert written["model_providers"]["local"]["http_headers"] == {"X-Team": 'a"b'}
    for dropped in ("profile", "profiles", "notify", "mcp_servers", "rules", "approval_policy"):
        assert dropped not in written


def test_the_fixed_keys_override_the_persons_policy(person, root):
    written = _written(codex_home.prepare(root))
    assert written["approvals_reviewer"] == "user"
    assert written["sandbox_mode"] == "danger-full-access"
    assert written["web_search"] == "disabled"
    assert written["check_for_update_on_startup"] is False
    assert written["shell_environment_policy"] == {"inherit": "all"}
    assert written["features"] == {
        "view_image": False,
        "multi_agent_v2": False,
        "remote_plugin": False,
        "goals": False,
        "apps": False,
        "image_generation": False,
        "browser_use": False,
        "browser_use_external": False,
        "browser_use_full_cdp_access": False,
        "browser_annotation_api": False,
        "computer_use": False,
        "in_app_browser": False,
        "in_app_local_automation": False,
        "plugins": False,
        "plugin_sharing": False,
        "skill_mcp_dependency_install": False,
        "tool_suggest": False,
        "guardian_approval": False,
        "auth_elicitation": False,
        "daemon_auto_start": False,
        "daemon_updates": False,
        "sleep_tool": False,
        "unified_exec_tty": False,
    }
    assert "approval_policy" not in written


def test_only_this_roots_trust_and_hook_state_are_carried(person, root):
    written = _written(codex_home.prepare(root))
    assert written["projects"] == {str(root): {"trust_level": "trusted"}}
    key = f"{root / '.codex' / 'hooks.json'}:post_tool_use:0:0"
    assert written["hooks"] == {"state": {key: {"trusted_hash": "sha256:abc"}}}


def test_a_person_with_no_config_gets_only_the_fixed_keys(tmp_path, root, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "empty"))
    written = _written(codex_home.prepare(root))
    assert set(written) == set(codex_home.FIXED) | {"projects"}
    assert written["projects"] == {str(root): {"trust_level": "untrusted"}}


def test_a_config_that_does_not_parse_refuses(person, root):
    (person / "config.toml").write_text("model = ", encoding="utf-8")
    with pytest.raises(UsageRefused, match="could not read"):
        codex_home.prepare(root)


def test_odd_but_valid_values_round_trip(tmp_path):
    values = {
        "a": 'tab\tdel\x7fquote"back\\slash é 😀',
        "b": [1, 2.5, True, "x"],
        "c": {"d e": {"f": float("inf")}},
        "n": float("nan"),
        "t": datetime.date(2026, 12, 2),
    }
    loaded = tomllib.loads(codex_home.dumps(values))
    assert loaded["a"] == values["a"] and loaded["b"] == values["b"]
    assert loaded["c"]["d e"]["f"] == float("inf") and loaded["n"] != loaded["n"]
    assert loaded["t"] == values["t"]


def test_a_value_toml_cannot_hold_refuses():
    with pytest.raises(UsageRefused, match="could not write"):
        codex_home.dumps({"a": object()})


@pytest.mark.skipif(os.name == "nt", reason="POSIX modes")
def test_the_home_is_private_and_the_config_too(person, root):
    home = codex_home.prepare(root)
    assert stat.S_IMODE(home.path.stat().st_mode) == 0o700
    assert stat.S_IMODE((home.path / "config.toml").stat().st_mode) == 0o600


def test_the_config_is_rewritten_whole_at_every_start(person, root):
    home = codex_home.prepare(root)
    (home.path / "config.toml").write_text('approvals_reviewer = "auto_review"\n', "utf-8")
    codex_home.prepare(root)
    assert _written(home)["approvals_reviewer"] == "user"
    assert not list(home.path.glob("*.tmp"))


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_auth_is_a_link_to_the_persons(person, root):
    home = codex_home.prepare(root)
    auth = home.path / "auth.json"
    assert auth.is_symlink() and auth.resolve() == (person / "auth.json").resolve()
    codex_home.prepare(root)
    assert auth.is_symlink()
    assert codex_home.settle(home) is None


def _copied(monkeypatch, root):
    def refuse(*_args, **_kwargs):
        raise OSError("no links here")

    monkeypatch.setattr(codex_home.os, "symlink", refuse)
    home = codex_home.prepare(root)
    assert not (home.path / "auth.json").is_symlink()
    return home


def test_a_link_that_cannot_be_made_falls_back_to_a_copy(person, root, monkeypatch):
    home = _copied(monkeypatch, root)
    assert (home.path / "auth.json").read_text(encoding="utf-8") == '{"token": "person"}'
    assert codex_home.settle(home) is None
    assert (person / "auth.json").read_text(encoding="utf-8") == '{"token": "person"}'


def test_a_refreshed_copy_goes_back_when_the_person_did_not_change(person, root, monkeypatch):
    home = _copied(monkeypatch, root)
    (home.path / "auth.json").write_text('{"token": "refreshed"}', encoding="utf-8")
    assert codex_home.settle(home) is None
    assert (person / "auth.json").read_text(encoding="utf-8") == '{"token": "refreshed"}'
    assert codex_home.settle(home) is None


def test_both_changed_keeps_the_persons_and_warns(person, root, monkeypatch, capsys):
    home = _copied(monkeypatch, root)
    (home.path / "auth.json").write_text('{"token": "webapp"}', encoding="utf-8")
    (person / "auth.json").write_text('{"token": "terminal"}', encoding="utf-8")
    message = codex_home.settle(home)
    assert "kept" in message and str(home.path / "auth.json") in message
    assert message in capsys.readouterr().err
    assert (person / "auth.json").read_text(encoding="utf-8") == '{"token": "terminal"}'
    codex_home.prepare(root)
    assert (home.path / "auth.json").read_text(encoding="utf-8") == '{"token": "terminal"}'


def test_a_copy_with_no_person_auth_is_left_alone(person, root, monkeypatch):
    (person / "auth.json").unlink()
    home = _copied(monkeypatch, root)
    assert not (home.path / "auth.json").exists()
    assert codex_home.settle(home) is None
    (home.path / "auth.json").write_text('{"token": "new"}', encoding="utf-8")
    assert codex_home.settle(home) is None
    assert (person / "auth.json").read_text(encoding="utf-8") == '{"token": "new"}'


def test_a_login_the_person_deleted_is_never_copied_back(person, root, monkeypatch):
    home = _copied(monkeypatch, root)
    (person / "auth.json").unlink()
    assert codex_home.settle(home) is None
    assert not (person / "auth.json").exists()
    assert not (home.path / "auth.json").exists()
    codex_home.prepare(root)
    assert codex_home.settle(home) is None
    assert not (person / "auth.json").exists()
    assert not (home.path / "auth.json").exists()


def test_a_login_deleted_while_the_server_was_down_is_removed_at_the_next_start(
    person, root, monkeypatch
):
    home = _copied(monkeypatch, root)
    (person / "auth.json").unlink()
    _auth_link.link(home.path, person)
    assert not (home.path / "auth.json").exists()
    assert codex_home.settle(home) is None
    assert not (person / "auth.json").exists()


def test_a_first_login_survives_a_start_that_never_settled_it(person, root, monkeypatch):
    (person / "auth.json").unlink()
    home = _copied(monkeypatch, root)
    (home.path / "auth.json").write_text('{"token": "new"}', encoding="utf-8")
    _auth_link.link(home.path, person)
    assert (home.path / "auth.json").read_text(encoding="utf-8") == '{"token": "new"}'
    assert codex_home.settle(home) is None
    assert (person / "auth.json").read_text(encoding="utf-8") == '{"token": "new"}'


def test_a_first_login_reaches_the_person_at_the_start_after_a_crash(person, root, monkeypatch):
    (person / "auth.json").unlink()
    home = _copied(monkeypatch, root)
    (home.path / "auth.json").write_text('{"token": "new"}', encoding="utf-8")
    codex_home.prepare(root)
    assert (person / "auth.json").read_text(encoding="utf-8") == '{"token": "new"}'
    assert (home.path / "auth.json").read_text(encoding="utf-8") == '{"token": "new"}'


def test_a_deleted_login_the_webapp_refreshed_meanwhile_is_not_copied_back(
    person, root, monkeypatch, capsys
):
    home = _copied(monkeypatch, root)
    (home.path / "auth.json").write_text('{"token": "refreshed"}', encoding="utf-8")
    (person / "auth.json").unlink()
    assert codex_home.settle(home) is None
    assert capsys.readouterr().err == ""
    assert not (person / "auth.json").exists()
    assert not (home.path / "auth.json").exists()


def test_a_new_login_after_a_deleted_one_reaches_the_person_like_a_first_one(
    person, root, monkeypatch
):
    home = _copied(monkeypatch, root)
    (person / "auth.json").unlink()
    codex_home.settle(home)
    codex_home.prepare(root)
    (home.path / "auth.json").write_text('{"token": "new"}', encoding="utf-8")
    assert codex_home.settle(home) is None
    assert (person / "auth.json").read_text(encoding="utf-8") == '{"token": "new"}'


def test_no_user_facing_text_names_an_issue():
    assert "#" not in codex_home.UNREADABLE + codex_home.UNWRITABLE + _auth_link.KEPT
    assert "#" not in _auth_link.UNKNOWN


def test_a_project_key_that_is_not_a_path_is_not_carried(root):
    person = {"projects": {"bad\x00key": {"trust_level": "trusted"}}}
    assert codex_home.config(person, root)["projects"] == {str(root): {"trust_level": "untrusted"}}


def test_a_key_whose_real_path_cannot_be_read_is_not_carried(root, monkeypatch):
    real = codex_home.os.path.realpath

    def unreadable(path, *args, **kwargs):
        if path == "unreadable":
            raise OSError(path)
        return real(path, *args, **kwargs)

    monkeypatch.setattr(codex_home.os.path, "realpath", unreadable)
    person = {"projects": {"unreadable": {"trust_level": "trusted"}}}
    assert codex_home.config(person, root)["projects"] == {str(root): {"trust_level": "untrusted"}}


def test_an_undecided_project_and_its_repository_are_written_untrusted(tmp_path):
    repository = tmp_path / "repository"
    root = repository / "a" / "project"
    root.mkdir(parents=True)
    (repository / ".git").mkdir()
    person = {"projects": {str(tmp_path): {"trust_level": "trusted"}}}
    assert codex_home.config(person, root)["projects"] == {
        str(root.resolve()): {"trust_level": "untrusted"},
        str(repository.resolve()): {"trust_level": "untrusted"},
    }
    assert codex_home.repository(root) == repository.resolve()
    assert codex_home.repository(tmp_path) is None


@pytest.mark.parametrize("decided", ["root", "repository"])
@pytest.mark.parametrize("level", ["trusted", "untrusted"])
def test_every_spelling_is_written_the_persons_decision_or_untrusted(tmp_path, decided, level):
    repository = tmp_path / "repository"
    root = repository / "project"
    root.mkdir(parents=True)
    (repository / ".git").write_text("gitdir: elsewhere\n")
    keys = {"root": str(root.resolve()), "repository": str(repository.resolve())}
    person = {"projects": {keys[decided]: {"trust_level": level}}}
    written = codex_home.config(person, root)["projects"]
    assert written == {
        key: {"trust_level": level if name == decided else "untrusted"}
        for name, key in keys.items()
    }


@pytest.mark.skipif(sys.platform == "win32", reason="Windows paths ignore case")
def test_a_decision_under_another_case_is_ignored(tmp_path):
    root = tmp_path / "Project"
    root.mkdir()
    person = {"projects": {str(root.resolve()).swapcase(): {"trust_level": "trusted"}}}
    written = codex_home.config(person, root)["projects"]
    assert written == {str(root.resolve()): {"trust_level": "untrusted"}}


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_decision_is_taken_only_where_its_real_path_is_the_roots(tmp_path):
    root, elsewhere = tmp_path / "project", tmp_path / "elsewhere"
    root.mkdir()
    elsewhere.mkdir()
    (tmp_path / "to-elsewhere").symlink_to(elsewhere)
    (tmp_path / "to-root").symlink_to(root)
    misleading = {str(tmp_path / "to-elsewhere"): {"trust_level": "trusted"}}
    written = codex_home.config({"projects": misleading}, root)["projects"]
    assert written == {str(root.resolve()): {"trust_level": "untrusted"}}
    linked = {str(tmp_path / "to-root"): {"trust_level": "trusted"}}
    written = codex_home.config({"projects": linked}, root)["projects"]
    assert written == {str(root.resolve()): {"trust_level": "trusted"}}
    assert str(tmp_path / "to-root") not in written


@pytest.mark.skipif(os.name == "nt", reason="POSIX modes")
def test_a_secret_is_private_from_the_moment_it_is_written(person, root, monkeypatch):
    seen = []
    real = codex_home.os.write

    def spying(descriptor, data):
        seen.append(stat.S_IMODE(os.fstat(descriptor).st_mode))
        return real(descriptor, data)

    monkeypatch.setattr(codex_home.os, "write", spying)
    _copied(monkeypatch, root)
    assert seen and set(seen) == {0o600}


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_link_planted_at_an_old_temporary_name_is_not_followed(person, root, tmp_path):
    home = codex_home.prepare(root)
    victim = tmp_path / "victim"
    victim.write_text("untouched", encoding="utf-8")
    for name in ("config.toml.tmp", "auth.json.tmp", ".auth.json.sha256.tmp", "auth.json.link"):
        os.symlink(victim, home.path / name)
    codex_home.prepare(root)
    assert victim.read_text(encoding="utf-8") == "untouched"
    assert (home.path / "auth.json").is_symlink()


def test_no_temporary_file_is_left_after_a_failed_write(person, root, monkeypatch):
    home = codex_home.prepare(root)

    def broken(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(codex_home.os, "replace", broken)
    with pytest.raises(OSError, match="disk full"):
        codex_home.prepare(root)
    assert sorted(p.name for p in home.path.iterdir()) == [
        ".auth.json.sha256",
        "auth.json",
        "config.toml",
    ]


def test_a_write_that_fails_midway_leaves_nothing(person, root, monkeypatch):
    home = codex_home.prepare(root)

    def broken(*_args):
        raise OSError("io error")

    monkeypatch.setattr(codex_home.os, "write", broken)
    with pytest.raises(OSError, match="io error"):
        codex_home.prepare(root)
    assert not [p for p in home.path.iterdir() if p.name.endswith(".tmp")]


def test_a_link_that_cannot_be_put_in_place_is_removed(person, root, monkeypatch):
    def linking(source, target):
        Path(target).write_bytes(Path(source).read_bytes())

    monkeypatch.setattr(codex_home.os, "symlink", linking)
    home = codex_home.prepare(root)
    real = codex_home.os.replace

    def refusing(source, target):
        if str(source).endswith(".link"):
            raise OSError("busy")
        return real(source, target)

    monkeypatch.setattr(codex_home.os, "replace", refusing)
    with pytest.raises(OSError, match="busy"):
        codex_home.prepare(root)
    assert not [p for p in home.path.iterdir() if p.name.endswith(".link")]


@pytest.mark.parametrize("order", [("trusted", "untrusted"), ("untrusted", "trusted")])
def test_two_spellings_of_one_folder_that_disagree_are_untrusted(tmp_path, order):
    root = tmp_path / "project"
    root.mkdir()
    spellings = (str(root), str(root) + os.sep)
    person = {"projects": {key: {"trust_level": level} for key, level in zip(spellings, order)}}
    written = codex_home.config(person, root)["projects"]
    assert written == {str(root.resolve()): {"trust_level": "untrusted"}}


def _lost_base(home):
    (home.path / _auth_link.BASE).unlink()


def _aged(path):
    os.utime(path, ns=(1_000_000_000, 1_000_000_000))
    return path.read_bytes(), path.stat().st_mtime_ns


def test_a_lost_base_with_a_deleted_login_copies_nothing_back_and_says_so(
    person, root, monkeypatch, capsys
):
    home = _copied(monkeypatch, root)
    _lost_base(home)
    (person / "auth.json").unlink()
    message = codex_home.settle(home)
    assert str(home.path / "auth.json") in message and str(person) in message
    assert message in capsys.readouterr().err
    assert not (person / "auth.json").exists()
    assert (home.path / "auth.json").read_text(encoding="utf-8") == '{"token": "person"}'


def test_a_lost_base_is_never_recorded_as_no_login_by_the_next_start(person, root, monkeypatch):
    home = _copied(monkeypatch, root)
    _lost_base(home)
    (person / "auth.json").unlink()
    codex_home.prepare(root)
    assert not (home.path / _auth_link.BASE).exists()
    assert codex_home.settle(home) is not None
    assert not (person / "auth.json").exists()
    assert (home.path / "auth.json").read_text(encoding="utf-8") == '{"token": "person"}'


def test_a_lost_base_leaves_the_persons_login_as_it_was_and_records_it_at_the_next_start(
    person, root, monkeypatch, capsys
):
    home = _copied(monkeypatch, root)
    _lost_base(home)
    (home.path / "auth.json").write_text('{"token": "refreshed"}', encoding="utf-8")
    before = _aged(person / "auth.json")
    assert codex_home.settle(home) in capsys.readouterr().err
    codex_home.prepare(root)
    assert _untouched_since(person / "auth.json") == before
    assert (home.path / "auth.json").read_text(encoding="utf-8") == '{"token": "person"}'
    assert codex_home.settle(home) is None


def test_a_lost_base_beside_a_copy_equal_to_the_persons_login_is_quiet(
    person, root, monkeypatch, capsys
):
    home = _copied(monkeypatch, root)
    _lost_base(home)
    assert codex_home.settle(home) is None
    assert capsys.readouterr().err == ""


def _untouched_since(path):
    return path.read_bytes(), path.stat().st_mtime_ns
