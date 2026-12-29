import json

from chitragupta.cli import review as review_main
from chitragupta.cli.review import uncited_cards as cards_cli
from chitragupta.core import config, review
from chitragupta.core.review import _uncited_render, uncited_cards
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_review_units import a_draft
from tests.core.review.test_uncited_cards import placed
from tests.kits.review import accept_agenda_ids


def test_uncited_cards_is_a_verb_not_an_aid():
    assert "uncited-cards" not in review.AIDS
    assert "uncited-cards" in review_main.VERBS


def test_the_json_is_the_core_payload_and_the_text_renders_it(isolated_config, capsys):
    draft = placed("survey.md")
    document = assert_same_dict("review uncited-cards", [str(draft)], capsys)
    core = uncited_cards.build_uncited_cards(draft)
    assert document["cards"] == core["cards"]
    assert document["verb"] == "review uncited-cards"
    text = cards_cli.render_text(document)
    assert "line 16 [bare] § 1. Introduction" in text
    assert "filed report: missing" in text


def test_the_entry_point_prints_every_card(isolated_config, capsys):
    draft = placed("survey.md")
    assert review_main.main(["uncited-cards", str(draft)]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"Uncited cards for {draft}: 8 cards\n")
    assert out.count("\nline ") == 8


def test_an_ordinary_genre_says_why_it_has_no_cards(isolated_config, capsys):
    draft = placed("staleness-tutorial.md")
    assert cards_cli.main([str(draft)]) == 0
    out = capsys.readouterr().out
    assert "Uncited prose is ordinary in a tutorial: no cards." in out
    assert "line " not in out


def test_the_genre_flag_reads_the_draft_strictly(isolated_config, capsys):
    draft = placed("staleness-tutorial.md")
    assert cards_cli.main([str(draft), "--genre", "survey", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert (document["genre_source"], bool(document["cards"])) == ("--genre", True)


def test_a_card_lists_its_search_and_accept_commands(isolated_config):
    draft = placed("survey.md")
    card = uncited_cards.build_uncited_cards(draft)["cards"][0]
    lines = _uncited_render.card_lines(card)
    assert lines[0] == "line 16 [bare] § 1. Introduction"
    assert lines[1] == f"  > {card['sentence']}"
    assert f"  find a source: {card['search']}" in lines
    assert f"  accept: {card['accept']}" in lines


def test_an_accepted_card_says_so_instead_of_offering_accept(isolated_config):
    draft = placed("survey.md")
    first = uncited_cards.build_uncited_cards(draft)["cards"][0]
    accept_agenda_ids(draft, [first["id"]])
    card = uncited_cards.build_uncited_cards(draft)["cards"][0]
    lines = _uncited_render.card_lines(card)
    assert lines[0] == "line 16 [accepted] § 1. Introduction"
    assert not any(line.startswith("  accept:") for line in lines)
    assert "  accepted: the agenda no longer flags it until it or its section changes" in lines


def test_a_card_too_long_to_search_says_so(isolated_config):
    draft = a_draft("Twins " + "drift " * 83 + "far away.\n")
    card = uncited_cards.build_uncited_cards(draft)["cards"][0]
    lines = _uncited_render.card_lines(card)
    assert lines[0] == "line 1 [bare] § (before the first heading)"
    assert "  find a source: too long to search; search a shorter phrase of it" in lines


def test_a_missing_draft_exits_one(isolated_config, capsys):
    assert cards_cli.main([str(config.CONTENT_DIR / "nope.md"), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["refusal"]["reason"] == "not_found"


def test_it_renders_from_its_payload(isolated_config, tmp_path, monkeypatch, capsys):
    draft = placed("survey.md")
    assert cards_cli.main([str(draft), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert_renders_from_its_payload(cards_cli.render_text, payload, tmp_path, monkeypatch)
