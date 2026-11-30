import importlib.metadata as md
import tomllib

import pytest

from chitragupta.core import envelope


@pytest.fixture
def uncached():
    envelope.version.cache_clear()
    yield
    envelope.version.cache_clear()


def _pyproject(tmp_path, text):
    path = tmp_path / "pyproject.toml"
    path.write_text(text, encoding="utf-8")
    return path


def _installed(monkeypatch, answer):
    def version(name):
        assert name == envelope.DISTRIBUTION
        if answer is None:
            raise md.PackageNotFoundError(name)
        return answer

    monkeypatch.setattr(md, "version", version)


class TestVersion:
    def test_a_checkout_reads_its_own_pyproject(self, uncached):
        with open(envelope.PYPROJECT, "rb") as handle:
            expected = tomllib.load(handle)["project"]["version"]
        assert envelope.version() == expected != "unknown"

    def test_the_checkout_wins_over_the_installed_distribution(
        self, uncached, tmp_path, monkeypatch
    ):
        path = _pyproject(tmp_path, '[project]\nname = "chitragupta-cli"\nversion = "1.2.3"\n')
        monkeypatch.setattr(envelope, "PYPROJECT", path)
        _installed(monkeypatch, "9.9.9")
        assert envelope.version() == "1.2.3"

    def test_a_wheel_with_no_pyproject_reads_the_installed_distribution(
        self, uncached, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(envelope, "PYPROJECT", tmp_path / "pyproject.toml")
        _installed(monkeypatch, "9.9.9")
        assert envelope.version() == "9.9.9"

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
        monkeypatch.setattr(envelope, "PYPROJECT", _pyproject(tmp_path, text))
        _installed(monkeypatch, "9.9.9")
        assert envelope.version() == "9.9.9"

    def test_neither_source_is_unknown(self, uncached, tmp_path, monkeypatch):
        monkeypatch.setattr(envelope, "PYPROJECT", tmp_path / "pyproject.toml")
        _installed(monkeypatch, None)
        assert envelope.version() == "unknown"

    def test_it_is_read_once_per_process(self, uncached, tmp_path, monkeypatch):
        path = _pyproject(tmp_path, '[project]\nname = "chitragupta-cli"\nversion = "1.2.3"\n')
        monkeypatch.setattr(envelope, "PYPROJECT", path)
        assert envelope.version() == "1.2.3"
        path.write_text(
            '[project]\nname = "chitragupta-cli"\nversion = "4.5.6"\n', encoding="utf-8"
        )
        assert envelope.version() == "1.2.3"


class TestEnvelope:
    def test_it_holds_the_verb_the_command_and_the_version_in_that_order(self):
        env = envelope.envelope("review agenda", "python -m chitragupta.review agenda d.md")
        assert list(env.items()) == [
            ("verb", "review agenda"),
            ("command", "python -m chitragupta.review agenda d.md"),
            ("version", envelope.version()),
        ]

    def test_two_calls_are_equal_and_carry_no_clock(self):
        first = envelope.envelope("doctor", "python -m chitragupta.doctor --json")
        second = envelope.envelope("doctor", "python -m chitragupta.doctor --json")
        assert first == second
        assert set(first) == {"verb", "command", "version"}


class TestEnveloped:
    def test_the_envelope_leads_and_the_payload_keeps_its_order(self):
        env = envelope.envelope("corpus ledger", "cmd")
        document = envelope.enveloped(env, {"view": "list", "rows": [], "count": 0})
        assert list(document) == ["verb", "command", "version", "view", "rows", "count"]

    @pytest.mark.parametrize("key", ["verb", "command", "version"])
    def test_a_payload_carrying_an_envelope_key_is_refused(self, key):
        env = envelope.envelope("corpus ledger", "cmd")
        with pytest.raises(ValueError, match=key):
            envelope.enveloped(env, {key: "mine"})
