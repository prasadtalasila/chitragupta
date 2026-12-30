import json
import os

import pytest

from chitragupta.cli.profile import card as cli
from chitragupta.cli import profile as layer
from tests.cli._same_dict import assert_same_dict
from tests.kits.cards import CARD


def test_list_prints_each_card(isolated_config, capsys):
    assert cli.main(["list"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("cs  sample  ")
    assert len(out.splitlines()) == 6


def test_list_json(cards, capsys):
    (cards / "ece.md").write_text(CARD, encoding="utf-8", newline="\n")
    (cards / "broken.md").write_text("# B\n", encoding="utf-8", newline="\n")
    assert cli.main(["list", "--json"]) == 0
    rows = {row["name"]: row for row in json.loads(capsys.readouterr().out)["cards"]}
    assert rows["ece"]["hides_sample"] is True and rows["broken"]["problems"] == 2
    assert cli.main(["list"]) == 0
    out = capsys.readouterr().out
    assert "(hides a sample)" in out and "(2 problem(s))" in out


def test_show_prints_the_text_and_its_json(cards, capsys):
    (cards / "mine.md").write_bytes(CARD.rstrip("\n").encode())
    assert cli.main(["show", "mine"]) == 0
    assert capsys.readouterr().out == CARD.rstrip("\n") + "\n"
    (cards / "mine.md").write_bytes(CARD.encode())
    assert cli.main(["show", "mine"]) == 0
    assert capsys.readouterr().out == CARD
    assert cli.main(["show", "mine", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["text"] == CARD


def test_check_exits_1_with_problems_and_0_without(cards, capsys):
    (cards / "mine.md").write_text(CARD, encoding="utf-8", newline="\n")
    assert cli.main(["check", "mine"]) == 0
    assert capsys.readouterr().out == "The card mine has no problems.\n"
    (cards / "bad.md").write_text("# B\n\n## Use freely\n- a\n", encoding="utf-8", newline="\n")
    assert cli.main(["check", "bad"]) == 1
    assert capsys.readouterr().out == "line 1: the card has no Reader\n"
    assert cli.main(["check", "bad", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["problems"][0]["line"] == 1


def test_copy_then_knows_takes_two_terms_then_delete(cards, capsys):
    assert cli.main(["copy", "ece-me", "mine"]) == 0
    assert "Copied to mine" in capsys.readouterr().out
    assert cli.main(["knows", "mine", "broker", "message queue"]) == 0
    assert "Updated mine" in capsys.readouterr().out
    text = (cards / "mine.md").read_text(encoding="utf-8")
    assert "- broker" in text and "- message queue" in text
    assert cli.main(["delete", "mine"]) == 0
    assert "Deleted mine" in capsys.readouterr().out
    assert not (cards / "mine.md").exists()


def test_a_refusal_is_a_line_and_its_exit_code(cards, capsys):
    assert cli.main(["knows", "ece", "broker"]) == 2
    assert "copy it first" in capsys.readouterr().err
    assert cli.main(["show", "nope"]) == 1
    assert "no card named" in capsys.readouterr().err
    assert cli.main(["copy", "ece", "ece-me"]) == 1
    assert "already the name of a card" in capsys.readouterr().err


def test_the_layer_dispatches_card(isolated_config, capsys):
    assert layer.main(["card", "list"]) == 0
    assert capsys.readouterr().out.startswith("cs  sample")
    assert layer.main([]) == 0
    assert "card" in capsys.readouterr().out


def test_each_verb_prints_its_text_from_its_document(cards, capsys):
    mine = cards / "mine.md"
    mine.write_text(CARD, encoding="utf-8", newline="\n")
    assert_same_dict("profile card list", [], capsys)
    assert_same_dict("profile card show", ["mine"], capsys)
    assert_same_dict("profile card check", ["mine"], capsys)
    assert_same_dict(
        "profile card copy", ["mine", "other"], capsys, between=(cards / "other.md").unlink
    )
    assert_same_dict(
        "profile card knows",
        ["mine", "broker"],
        capsys,
        between=lambda: mine.write_text(CARD, encoding="utf-8", newline="\n"),
    )
    assert_same_dict(
        "profile card delete",
        ["mine"],
        capsys,
        between=lambda: mine.write_text(CARD, encoding="utf-8", newline="\n"),
    )


@pytest.mark.skipif(os.name == "nt", reason="symlinks need a privilege on Windows")
def test_a_symlinked_card_prints_none_of_its_target(cards, tmp_path, capsys):
    target = tmp_path / "secret.md"
    target.write_text(
        CARD.replace("A reader.", "TOPSECRET reader."), encoding="utf-8", newline="\n"
    )
    (cards / "mine.md").symlink_to(target)
    for argv in (["show", "mine"], ["check", "mine"], ["copy", "mine", "x"], ["list"]):
        cli.main(argv)
        out, err = capsys.readouterr()
        assert "TOPSECRET" not in out + err
    assert cli.main(["show", "mine"]) == 1
    capsys.readouterr()
    assert cli.main(["list"]) == 0
    assert "mine: " in capsys.readouterr().err
