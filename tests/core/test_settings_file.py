import json
import tomllib

import pytest

from chitragupta.core import security_log, settings
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import available, checks, file, save

TEXT = ['a "b"', "C:\\papers\\x.bib", "two\nlines", "bibliografía.bib", "a\x7fb"]


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch):
    for setting in settings.SETTINGS:
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.setattr(available, "missing", frozenset)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    root = tmp_path / "project"
    root.mkdir()
    return root


def write(root, text):
    (root / "config.toml").write_text(text, encoding="utf-8")


def test_a_missing_file_reads_as_every_default(project):
    current = file.read(project)
    assert current.stamp == ""
    assert current.values == {s.name: s.default for s in settings.SETTINGS}
    assert current.unknown == ()


def test_unknown_keys_are_named(project):
    write(project, 'top = 1\n[bib]\ncollections_field = "x"\n[odd]\nkey = 1\n')
    assert set(file.read(project).unknown) == {"top", "bib.collections_field", "odd.key"}


def test_invalid_toml_names_the_line(project):
    write(project, "[bib]\npath = \n")
    with pytest.raises(Refusal, match="line 2"):
        file.read(project)


def test_text_that_is_not_utf8_is_refused(project):
    (project / "config.toml").write_bytes(b"\xff\xfe")
    with pytest.raises(Refusal, match="UTF-8"):
        file.read(project)


def test_only_values_that_differ_from_the_default_are_written(project):
    defaults = file.read(project).values
    assert "=" not in file.render(defaults)
    text = file.render(defaults | {"parser.backend": "docling"})
    help_line = settings.by_name("parser.backend").help
    assert f'[parser]\n# {help_line}\nbackend = "docling"\n' in text


@pytest.mark.parametrize("value", TEXT)
def test_a_text_value_survives_a_write_and_reload(project, value):
    text = file.render(file.read(project).values | {"bib.path": value})
    assert tomllib.loads(text)["bib"]["path"] == value


@pytest.mark.parametrize("value", ["/", "~", "~/.config/x", "..", ".", ".hidden"])
def test_an_unsafe_content_dir_is_an_error(project, value):
    found = checks.review(project, file.read(project), {"content.dir": value})
    assert "content.dir" in found.errors


def test_the_home_folder_is_refused_as_content_dir(project, tmp_path):
    found = checks.review(project, file.read(project), {"content.dir": str(tmp_path / "home")})
    assert "content.dir" in found.errors


def test_default_content_is_accepted_in_a_project_under_a_hidden_folder(tmp_path, project):
    hidden = tmp_path / ".hidden" / "project"
    hidden.mkdir(parents=True)
    assert checks.review(hidden, file.read(hidden), {}).errors == {}


def test_a_bad_value_already_in_the_file_is_flagged_until_fixed(project):
    write(project, '[retrieval]\nb = "half"\n')
    current = file.read(project)
    assert "retrieval.b" in checks.review(project, current, {}).errors
    assert checks.review(project, current, {"retrieval.b": "0.5"}).errors == {}


def test_save_writes_and_logs_the_names_only(project):
    review = save.save(project, {"bib.path": "mine.bib"}, "")
    assert [(c.name, c.old, c.new) for c in review.changes] == [
        ("bib.path", "papers/bibliography.bib", "mine.bib")
    ]
    assert tomllib.loads((project / "config.toml").read_text())["bib"]["path"] == "mine.bib"
    line = json.loads(security_log.path(project).read_text().splitlines()[-1])
    assert line["event"] == "config_saved" and line["changed"] == ["bib.path"]
    assert "mine.bib" not in json.dumps(line)


def test_save_keeps_a_link_to_the_file(project, tmp_path):
    real = tmp_path / "real.toml"
    real.write_text("", encoding="utf-8")
    (project / "config.toml").symlink_to(real)
    save.save(project, {"bib.path": "mine.bib"}, file.read(project).stamp)
    assert (project / "config.toml").is_symlink()
    assert "mine.bib" in real.read_text()


def test_a_changed_file_refuses_the_save_and_is_left_alone(project):
    stamp = file.read(project).stamp
    write(project, "# mine\n")
    with pytest.raises(Refusal, match="changed"):
        save.save(project, {"bib.path": "mine.bib"}, stamp)
    assert (project / "config.toml").read_text() == "# mine\n"


def test_an_invalid_value_refuses_the_save(project):
    with pytest.raises(Refusal, match="retrieval.b"):
        save.save(project, {"retrieval.b": "9"}, "")
    assert not (project / "config.toml").exists()


def test_what_the_loader_refuses_is_an_error(project, monkeypatch):
    monkeypatch.setattr(checks, "LOAD", "raise SystemExit('the loader says no')")
    errors = checks.review(project, file.read(project), {"bib.path": "a.bib"}).errors
    assert errors == {"config.toml": "the loader says no"}


def test_the_candidate_is_loaded_without_environment_overrides(project, monkeypatch):
    monkeypatch.setenv("RETRIEVAL_B", "nonsense")
    review = checks.review(project, file.read(project), {"retrieval.k1": "2"})
    assert review.errors == {}
    assert any("RETRIEVAL_B" in warning for warning in review.warnings)


def test_warnings_name_unknown_keys_a_moved_path_and_a_changed_model(project):
    write(project, "[odd]\nkey = 1\n")
    ledger = project / "content" / "ledger.sqlite"
    ledger.parent.mkdir()
    ledger.touch()
    edits = {"bib.path": "a.bib", "enrich.embedding_model": "some/model"}
    warnings = " | ".join(checks.review(project, file.read(project), edits).warnings)
    assert "odd.key" in warnings
    assert "bib.path" in warnings and "not moved" in warnings
    assert "enrich.embedding_model" in warnings and "download" in warnings
