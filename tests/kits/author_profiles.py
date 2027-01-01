import pytest

from chitragupta.core import config

PROFILE = """title = "Mine"
summary = "My own way."
genres = ["textbook-chapter", "thesis-chapter"]

[[prefers]]
id = "WE1"
where = "section"
core = true
"""


@pytest.fixture
def profiles(isolated_config, tmp_path, monkeypatch):
    samples = tmp_path / "samples"
    samples.mkdir()
    (samples / "plain.toml").write_text(
        PROFILE.replace("Mine", "Plain"), encoding="utf-8", newline="\n"
    )
    monkeypatch.setattr(config, "SAMPLE_PROFILES_DIR", samples)
    config.AUTHOR_PROFILES_DIR.mkdir(parents=True)
    return config.AUTHOR_PROFILES_DIR


def write(folder, name, text=PROFILE):
    path = folder / f"{name}.toml"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path
