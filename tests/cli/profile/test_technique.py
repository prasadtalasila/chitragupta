import json

from chitragupta.cli.profile import technique as cli
from tests.cli._same_dict import assert_same_dict


def out(capsys, *argv):
    assert cli.main(list(argv)) == 0
    return capsys.readouterr().out


def test_list_prints_an_id_and_a_name(isolated_config, capsys):
    lines = out(capsys, "list", "--family", "WE", "--genre", "tutorial").splitlines()
    assert lines[0] == "WE1  Let a plausible attempt fail, then repair it"
    assert not [line for line in lines if line.startswith("WE2 ")]


def test_list_json(isolated_config, capsys):
    rows = json.loads(out(capsys, "list", "--family", "CS", "--json"))["techniques"]
    assert rows[0]["kind"] == "shape"


def test_show_a_technique(isolated_config, capsys):
    said = out(capsys, "show", "SA4")
    assert said.startswith("SA4 stands for WE1.\n\nWE1  Let a plausible attempt fail")
    assert "Check: The failed attempt is on the page" in said
    assert "Needs the author: nothing" in said
    assert "Standards: T5, T13" in said
    assert "Genres" not in said


def test_show_says_what_is_strained_and_what_a_genre_decides(isolated_config, capsys):
    said = out(capsys, "show", "CA7")
    assert "Strains: §4.26\n" in said
    assert (
        "Genres: survey must not, thesis-chapter must, tutorial must not, digest must not" in said
    )
    assert "Why: survey file: no advocacy" in said
    assert 'Strains: §4.25 if it opens "this chapter' in out(capsys, "show", "CA3")
    assert "Standards" not in out(capsys, "show", "SA10")


def test_show_a_shape(isolated_config, capsys):
    said = out(capsys, "show", "CS6")
    assert said.startswith("CS6  The claim first\n")
    assert "Steps: CA3 Announce the route and keep to it > NA10 " in said
    assert "Does not suit: survey, tutorial, digest" in said
    assert "Use it when a thesis is defended across a whole book." in said


def test_show_a_shape_that_suits_all_but_the_digest(isolated_config, capsys):
    assert "Does not suit: survey, digest" in out(capsys, "show", "SS4")


def test_show_a_mistake(isolated_config, capsys):
    said = out(capsys, "show", "PF20")
    assert said.startswith("PF20  The comparison without its limit\n")
    assert "A mistake to look for in a draft; no profile can choose it." in said
    assert "Unmet: A comparison with no limit" in said


def test_an_unknown_id_exits_1(isolated_config, capsys):
    assert cli.main(["show", "ZZ9"]) == 1
    assert "ZZ9" in capsys.readouterr().err


def test_each_verb_prints_its_text_from_its_document(isolated_config, capsys):
    assert_same_dict("profile technique list", ["--family", "WE"], capsys)
    for key in ("SA4", "CS6", "PF20"):
        assert_same_dict("profile technique show", [key], capsys)
