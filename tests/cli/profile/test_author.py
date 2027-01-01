import json

import pytest

from chitragupta.cli.profile import author as cli
from tests.cli._same_dict import assert_same_dict
from tests.kits.author_profiles import PROFILE, write


def test_list_prints_each_profile(profiles, capsys):
    write(profiles, "plain")
    write(profiles, "broken", "title = 3\n")
    assert cli.main(["list"]) == 0
    assert capsys.readouterr().out == (
        "broken  yours  broken  (4 problem(s))\n"
        "plain  yours  Mine: My own way.  [textbook-chapter, thesis-chapter]  (hides a sample)\n"
    )


def test_the_shipped_profiles_are_listed(isolated_config, capsys):
    assert cli.main(["list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)["profiles"]
    assert [row["name"] for row in rows] == [
        "build-and-repair",
        "claim-and-rival",
        "plain-guide",
        "principle-then-product",
        "rule-and-practice",
        "try-and-see",
    ]
    assert {row["problems"] for row in rows} == {0}


def test_show_prints_the_text(profiles, capsys):
    write(profiles, "mine", PROFILE.rstrip("\n"))
    assert cli.main(["show", "mine"]) == 0
    assert capsys.readouterr().out == PROFILE


def test_check_exits_1_with_problems_and_0_without(profiles, capsys):
    write(profiles, "mine")
    assert cli.main(["check", "mine"]) == 0
    assert capsys.readouterr().out == "The author profile mine has no problems.\n"
    write(profiles, "bad", PROFILE.replace("WE1", "ZZ9"))
    assert cli.main(["check", "bad"]) == 1
    assert capsys.readouterr().out == "ZZ9 is not in the catalogue.\n"


def test_copy_then_delete(profiles, capsys):
    assert cli.main(["copy", "plain", "mine"]) == 0
    said = capsys.readouterr().out
    assert "Copied to mine" in said
    assert "profile author check mine" in said
    assert (profiles / "mine.toml").exists()
    assert cli.main(["delete", "mine"]) == 0
    assert "Deleted your author profile mine" in capsys.readouterr().out
    assert not (profiles / "mine.toml").exists()


def test_card_prints_the_card_of_a_genre(profiles, capsys):
    assert cli.main(["card", "plain", "--genre", "thesis-chapter"]) == 0
    assert capsys.readouterr().out.startswith("# Author card: Plain (thesis chapter)\n")
    assert cli.main(["card", "plain", "--genre", "survey"]) == 2
    assert "does not suit a survey" in capsys.readouterr().err


def test_card_needs_a_genre(profiles, capsys):
    with pytest.raises(SystemExit):
        cli.main(["card", "plain"])
    assert "--genre" in capsys.readouterr().err


def test_each_verb_prints_its_text_from_its_document(profiles, capsys):
    mine = write(profiles, "mine")
    assert_same_dict("profile author list", [], capsys)
    assert_same_dict("profile author show", ["mine"], capsys)
    assert_same_dict("profile author check", ["mine"], capsys)
    assert_same_dict("profile author card", ["mine", "--genre", "thesis-chapter"], capsys)
    other = profiles / "other.toml"
    assert_same_dict("profile author copy", ["mine", "other"], capsys, between=other.unlink)
    assert_same_dict(
        "profile author delete",
        ["mine"],
        capsys,
        between=lambda: mine.write_text(PROFILE, encoding="utf-8", newline="\n"),
    )
