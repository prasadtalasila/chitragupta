import importlib.metadata as md
import tomllib

import pytest

from chitragupta.core import envelope, import_probe, version


@pytest.fixture
def uncached():
    version.version.cache_clear()
    yield
    version.version.cache_clear()


def _pyproject(tmp_path, text):
    path = tmp_path / "pyproject.toml"
    path.write_text(text, encoding="utf-8")
    return path


def _installed(monkeypatch, answer):
    def installed(name):
        assert name == version.DISTRIBUTION
        if answer is None:
            raise md.PackageNotFoundError(name)
        return answer

    monkeypatch.setattr(md, "version", installed)


class TestVersion:
    def test_a_checkout_reads_its_own_pyproject(self, uncached):
        with open(version.PYPROJECT, "rb") as handle:
            expected = tomllib.load(handle)["project"]["version"]
        assert version.version() == expected != "unknown"

    def test_the_checkout_wins_over_the_installed_distribution(
        self, uncached, tmp_path, monkeypatch
    ):
        path = _pyproject(tmp_path, '[project]\nname = "chitragupta-cli"\nversion = "1.2.3"\n')
        monkeypatch.setattr(version, "PYPROJECT", path)
        _installed(monkeypatch, "9.9.9")
        assert version.version() == "1.2.3"

    def test_a_wheel_with_no_pyproject_reads_the_installed_distribution(
        self, uncached, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(version, "PYPROJECT", tmp_path / "pyproject.toml")
        _installed(monkeypatch, "9.9.9")
        assert version.version() == "9.9.9"

    @pytest.mark.parametrize(
        "text",
        [
            '[project]\nname = "another-wheel"\nversion = "0.1.0"\n',
            'project = "not a table"\n',
            '[tool.other]\nname = "chitragupta-cli"\n',
            "not toml at all = = =\n",
        ],
        ids=["foreign", "not-a-table", "no-project", "malformed"],
    )
    def test_a_pyproject_that_is_not_this_projects_is_ignored(
        self, uncached, tmp_path, monkeypatch, text
    ):
        monkeypatch.setattr(version, "PYPROJECT", _pyproject(tmp_path, text))
        _installed(monkeypatch, "9.9.9")
        assert version.version() == "9.9.9"

    def test_neither_source_is_unknown(self, uncached, tmp_path, monkeypatch):
        monkeypatch.setattr(version, "PYPROJECT", tmp_path / "pyproject.toml")
        _installed(monkeypatch, None)
        assert version.version() == "unknown"

    def test_it_is_read_once_per_process(self, uncached, tmp_path, monkeypatch):
        path = _pyproject(tmp_path, '[project]\nname = "chitragupta-cli"\nversion = "1.2.3"\n')
        monkeypatch.setattr(version, "PYPROJECT", path)
        assert version.version() == "1.2.3"
        path.write_text(
            '[project]\nname = "chitragupta-cli"\nversion = "4.5.6"\n', encoding="utf-8"
        )
        assert version.version() == "1.2.3"

    def test_every_reader_of_the_running_version_agrees(self):
        assert envelope.version is version.version
        assert import_probe.probed_version() == version.version()


class TestDistributionVersion:
    def test_it_is_the_installed_version_whatever_the_checkout_says(self, monkeypatch):
        _installed(monkeypatch, "9.9.9")
        assert version.distribution_version() == "9.9.9" != version.version()

    def test_nothing_installed_is_none(self, monkeypatch):
        _installed(monkeypatch, None)
        assert version.distribution_version() is None
