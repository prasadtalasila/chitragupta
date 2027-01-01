from pathlib import Path

import pytest

from chitragupta.core.draft.style.spelling import actions, suggest
from chitragupta.core.refusals import EnvironmentRefused, UsageRefused


def test_add_list_and_remove(isolated_config):
    assert actions.build_style_add_word("Kalman")["added"]
    assert not actions.build_style_add_word("kalman")["added"]
    assert actions.build_style_words()["words"] == ["Kalman"]
    assert actions.build_style_remove_word("Kalman")["removed"]
    assert not actions.build_style_remove_word("Kalman")["removed"]
    assert actions.build_style_words()["words"] == []


def test_suggest_answers_for_one_word(isolated_config, monkeypatch):
    seen = []
    monkeypatch.setattr(suggest, "suggest", lambda word, draft: seen.append(draft) or ["the"])
    assert actions.build_style_suggest("teh")["suggestions"] == ["the"]
    assert actions.build_style_suggest("teh", "content/drafts/x.md")["word"] == "teh"
    assert seen == [None, Path("content/drafts/x.md")]
    with pytest.raises(UsageRefused):
        actions.build_style_suggest("two words")


def test_a_broken_settings_file_is_refused(isolated_config, monkeypatch):
    def broken(word, draft):
        raise ValueError("malformed TOML")

    monkeypatch.setattr(suggest, "suggest", broken)
    with pytest.raises(UsageRefused, match="malformed"):
        actions.build_style_suggest("teh")


def test_a_file_that_will_not_decode_is_refused_as_one(isolated_config, monkeypatch):
    def undecodable(word, draft):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "planted")

    monkeypatch.setattr(suggest, "suggest", undecodable)
    with pytest.raises(EnvironmentRefused, match="not UTF-8"):
        actions.build_style_suggest("teh")
