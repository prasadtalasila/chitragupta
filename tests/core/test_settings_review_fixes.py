import os
import stat

import pytest

from chitragupta.core import project_root, settings
from chitragupta.core.policy import decide
from chitragupta.core.settings import available, checks, file, save, values


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch):
    for setting in settings.SETTINGS:
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.delenv("CHITRAGUPTA_PROJECT", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(available, "missing", frozenset)
    root = tmp_path / "project"
    root.mkdir()
    return root


def write(root, text):
    (root / "config.toml").write_text(text, encoding="utf-8")


def test_the_folder_you_are_in_wins_over_the_checkout_beside_the_package(
    project, monkeypatch, tmp_path
):
    checkout = tmp_path / "checkout"
    (checkout / "chitragupta").mkdir(parents=True)
    write(checkout, "")
    (project / "config.toml.example").write_text("", encoding="utf-8")
    monkeypatch.setattr(project_root, "PACKAGE_ROOT", checkout / "chitragupta")
    monkeypatch.chdir(project)
    assert project_root.discover_setup_root() == project
    bare = tmp_path / "bare"
    bare.mkdir()
    monkeypatch.chdir(bare)
    assert project_root.discover_setup_root() == checkout


@pytest.mark.parametrize(
    "line",
    [
        "chitragupta config set bib.path x --yes",
        "python -m chitragupta.config set bib.path x",
        "python -P -m chitragupta config set content.dir /tmp/a",
        "cg config wizard --json",
    ],
)
def test_the_policy_refuses_a_change_whatever_follows_the_verb(line):
    assert decide._always_denied(line)


@pytest.mark.parametrize(
    "text,name",
    [
        ("[bib]\npath = 42\n", "bib.path"),
        ('[parser]\nocr = "true"\n', "parser.ocr"),
        ("[parser]\ndocument_timeout = false\n", "parser.document_timeout"),
        ('[retrieval]\nb = "0.5"\n', "retrieval.b"),
        ('[style]\nlanguage = {token = "sk-secret"}\n', "style.language"),
    ],
)
def test_a_value_of_the_wrong_type_is_flagged_and_never_converted(project, text, name):
    write(project, text)
    current = file.read(project)
    found = checks.review(project, current, {"review.check_count": "7"})
    assert name in found.errors
    assert "sk-secret" not in f"{found.errors} {values.to_text(current.values[name])}"


def test_fixing_a_wrong_type_clears_the_error(project):
    write(project, "[bib]\npath = 42\n")
    found = checks.review(project, file.read(project), {"bib.path": "a.bib"})
    assert found.errors == {} and [c.name for c in found.changes] == ["bib.path"]


def test_a_whole_float_the_loader_takes_does_not_block_a_save(project):
    write(project, "[parser]\nmin_tokens = 200.0\n")
    assert checks.review(project, file.read(project), {"review.check_count": "7"}).errors == {}


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_a_save_keeps_the_files_permissions(project):
    write(project, "")
    (project / "config.toml").chmod(0o600)
    save.save(project, {"bib.path": "a.bib"}, file.read(project).stamp)
    assert stat.S_IMODE((project / "config.toml").stat().st_mode) == 0o600


def test_a_content_folder_left_as_it_is_blocks_no_save(project, tmp_path):
    hidden = tmp_path / ".data"
    hidden.mkdir()
    (project / "content").symlink_to(hidden)
    assert checks.review(project, file.read(project), {"bib.path": "a.bib"}).errors == {}


def test_the_filesystem_root_is_refused_as_content_dir(project):
    errors = checks.review(project, file.read(project), {"content.dir": project.anchor}).errors
    assert "content.dir" in errors


def test_a_nul_character_is_refused(project):
    assert "bib.path" in checks.review(project, file.read(project), {"bib.path": "a\0b"}).errors
