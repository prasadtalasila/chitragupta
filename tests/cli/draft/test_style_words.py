import json

import pytest

from chitragupta.cli.draft import style
from chitragupta.core.draft.style.spelling import suggest
from tests.cli._same_dict import assert_same_dict


def said(capsys, *argv):
    assert style.main(list(argv)) == 0
    return capsys.readouterr().out


def test_the_word_list_verbs(isolated_config, capsys):
    assert said(capsys, "words").startswith("no words in ")
    assert said(capsys, "add-word", "Kalman").startswith("Kalman: added to ")
    assert said(capsys, "add-word", "Kalman").startswith("Kalman: already in ")
    assert said(capsys, "words") == "Kalman\n"
    assert said(capsys, "remove-word", "Kalman").startswith("Kalman: removed from ")
    assert said(capsys, "remove-word", "Kalman").startswith("Kalman: not in ")


@pytest.mark.parametrize(("found", "text"), [(["the", "ten"], "the\nten\n"), ([], "no sugg")])
def test_suggest(isolated_config, monkeypatch, capsys, found, text):
    monkeypatch.setattr(suggest, "suggest", lambda word, draft: found)
    assert said(capsys, "suggest", "teh").startswith(text)
    assert json.loads(said(capsys, "suggest", "teh", "--json"))["suggestions"] == found


def test_what_is_not_one_word_is_refused(isolated_config, capsys):
    assert style.main(["add-word", "two words"]) == 2
    assert "not one word" in capsys.readouterr().err


def test_each_verbs_text_is_what_its_json_renders(isolated_config, monkeypatch, capsys):
    monkeypatch.setattr(suggest, "suggest", lambda word, draft: ["the"])
    assert_same_dict("draft style suggest", ["teh"], capsys)
    said(capsys, "add-word", "Kalman")
    assert_same_dict("draft style add-word", ["Kalman"], capsys)
    assert_same_dict("draft style words", [], capsys)
    assert_same_dict("draft style remove-word", ["absent"], capsys)
