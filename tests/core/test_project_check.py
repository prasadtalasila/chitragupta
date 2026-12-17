import pytest

from chitragupta.core import project_check
from chitragupta.core.config_load import NoProjectError


def test_in_a_project_it_is_the_approval_log_line(monkeypatch, tmp_path):
    monkeypatch.setattr(project_check.security_log, "doctor_line", lambda root: f"[ok] {root.name}")
    assert project_check.check(tmp_path) == [f"[ok] {tmp_path.name}"]


@pytest.mark.parametrize(
    ("checkout", "fix"),
    [(False, "run `chitragupta init`"), (True, "run `cp config.toml.example config.toml`")],
)
def test_without_one_it_says_so_and_names_the_fix(checkout, fix, monkeypatch, tmp_path):
    def missing(name):
        raise NoProjectError(tmp_path / "config.toml", checkout=checkout)

    monkeypatch.setattr(project_check.importlib, "import_module", missing)
    assert project_check.check(tmp_path) == [f"[project] no project yet: {fix}"]
