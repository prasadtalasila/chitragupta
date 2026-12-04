from chitragupta.core import agent_layout, config, webapp_runtime


def test_terminal_layout_uses_the_config_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BIB_FILE_PATH", tmp_path / "refs" / "library.bib")
    found = agent_layout.terminal_layout(tmp_path)
    assert found.bib == tmp_path / "refs" / "library.bib"
    assert found.scope_dir == webapp_runtime.folder(tmp_path)
    assert found.opencode_dirs == (agent_layout.person_data(), agent_layout.person_config())


def test_codex_dirs_add_codex_home_when_set(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "cx"))
    found = agent_layout.layout(
        tmp_path, tmp_path / "scopes", tmp_path / "h", opencode_home=tmp_path / "o"
    )
    assert found.codex_dirs[-1] == tmp_path / "cx"
    assert found.codex_home == tmp_path / "h"
    assert found.opencode_home == tmp_path / "o"


def test_codex_dirs_default_to_dot_codex(tmp_path, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    found = agent_layout.layout(tmp_path, tmp_path / "scopes")
    assert len(found.codex_dirs) == 1
