import json
import stat
import sys
from pathlib import Path

import pytest

import chitragupta
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent import _opencode_hook
from chitragupta.webapp.agent import _opencode_plugin_files as pf


def _layout(tmp_path):
    root = tmp_path / "project"
    return Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=tmp_path,
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
        opencode_home=tmp_path / "home",
    )


def _beside(scope_file, suffix):
    return scope_file.with_name(scope_file.name + suffix)


def test_the_settings_name_this_python_the_hook_and_the_packages_directory():
    found = pf.settings({"XDG_DATA_HOME": "/person/data"})
    assert found == {
        "python": sys.executable,
        "hook": str(Path(_opencode_hook.__file__)),
        "pythonpath": str(Path(chitragupta.__file__).resolve().parent.parent),
        "xdg": {"XDG_CONFIG_HOME": "", "XDG_DATA_HOME": "/person/data", "XDG_STATE_HOME": ""},
    }


def test_the_plugin_and_the_hook_ship_beside_this_module():
    assert pf.PLUGIN.is_file()
    assert pf.HOOK.is_file()


def test_writing_leaves_the_settings_and_the_layout_and_clears_a_stale_ready_file(tmp_path):
    scope_file = tmp_path / "scope-1"
    _beside(scope_file, pf.READY_SUFFIX).write_text("", encoding="utf-8")
    layout = _layout(tmp_path)
    pf.write(scope_file, layout, {})
    assert not pf.ready(scope_file)
    settings = json.loads(_beside(scope_file, pf.SETTINGS_SUFFIX).read_text(encoding="utf-8"))
    assert settings == pf.settings({})
    document = json.loads(_beside(scope_file, ".layout.json").read_text(encoding="utf-8"))
    assert _opencode_hook.read_layout(document) == layout


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")
def test_both_files_are_private(tmp_path):
    scope_file = tmp_path / "scope-1"
    pf.write(scope_file, _layout(tmp_path), {})
    for suffix in (pf.SETTINGS_SUFFIX, ".layout.json"):
        assert stat.S_IMODE(_beside(scope_file, suffix).stat().st_mode) == 0o600


def test_the_ready_file_is_seen_and_removed_with_the_rest(tmp_path):
    scope_file = tmp_path / "scope-1"
    pf.write(scope_file, _layout(tmp_path), {})
    _beside(scope_file, pf.READY_SUFFIX).write_text("", encoding="utf-8")
    assert pf.ready(scope_file)
    pf.remove(scope_file)
    pf.remove(scope_file)
    assert list(tmp_path.iterdir()) == []
