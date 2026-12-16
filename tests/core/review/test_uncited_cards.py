import json
import os
import shlex
import shutil
from pathlib import Path

from chitragupta.core import config, review
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.review import _uncited_cards, sources, uncited_cards, uncited_prose
from chitragupta.core.review.agenda import _accept
from tests.core.review.test_review_units import a_draft

SAMPLE = Path(__file__).resolve().parents[3] / "docs/examples/sample-project/content"


def placed(name):
    stem = Path(name).stem
    draft = config.DRAFTS_DIR / "dt-overview" / name
    draft.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(SAMPLE / "drafts" / "dt-overview" / name, draft)
    scope = config.DOSSIERS_DIR / "dt-overview" / stem / "scope.md"
    scope.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(SAMPLE / "dossiers" / "dt-overview" / stem / "scope.md", scope)
    return draft


def accept(draft, ids):
    path = _accept.accepted_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"accepted": [{"id": i} for i in ids]}), encoding="utf-8")


def test_cards_follow_aid_order_and_state(isolated_config):
    draft = placed("survey.md")
    payload = uncited_cards.build_uncited_cards(draft)
    cards = payload["cards"]
    assert len(cards) == 8
    assert (cards[0]["line"], cards[0]["state"]) == (16, "bare")
    assert {card["state"] for card in cards[1:]} == {"in-block"}
    assert cards[0]["section"] == "1. Introduction"
    assert payload["fingerprint"] == fingerprint([draft])
    assert payload["fingerprint"] == sources.build_sources(draft)["fingerprint"]
    assert payload["verb"] == "review uncited-cards"
    assert payload["aid"] == "uncited"
    assert payload["refile_running"] is False
    assert payload["latex"] is False
    assert payload["note"] is None
    assert (payload["genre"], payload["genre_source"], payload["standing"]) == (
        "survey",
        "scope.md",
        "exceptional",
    )


def test_cards_carry_the_findings_ids_and_spans(isolated_config):
    draft = placed("survey.md")
    report = uncited_prose.build_report(draft, *uncited_prose.resolve(draft, None))
    found = uncited_prose.findings(report)
    cards = uncited_cards.build_uncited_cards(draft)["cards"]
    assert [(c["id"], c["line"], c["span"]) for c in cards] == [
        (f["id"], f["line"], f["span"]) for f in found
    ]


def test_accepted_state_from_record(isolated_config):
    draft = placed("survey.md")
    first = uncited_cards.build_uncited_cards(draft)["cards"][0]
    accept(draft, [first["id"]])
    cards = uncited_cards.build_uncited_cards(draft)["cards"]
    assert cards[0]["state"] == "accepted"
    assert {card["state"] for card in cards[1:]} == {"in-block"}


def test_duplicate_sentence_same_section_both_cards(isolated_config):
    draft = a_draft("# Twins\n\nTwins drift.\n\nTwins drift.\n")
    cards = uncited_cards.build_uncited_cards(draft)["cards"]
    assert [card["line"] for card in cards] == [3, 5]
    assert cards[0]["id"] == cards[1]["id"]
    accept(draft, [cards[0]["id"]])
    after = uncited_cards.build_uncited_cards(draft)["cards"]
    assert [card["state"] for card in after] == ["accepted", "accepted"]


def test_report_states(isolated_config):
    draft = placed("survey.md")
    assert uncited_cards.build_uncited_cards(draft)["report"] == "missing"
    uncited_prose.build_uncited(draft, formats=["md"], write=True)
    filed = review.report_path(draft, "uncited", "json")
    later = draft.stat().st_mtime + 10
    os.utime(filed, (later, later))
    assert uncited_cards.build_uncited_cards(draft)["report"] == "current"
    os.utime(draft, (later + 10, later + 10))
    assert uncited_cards.build_uncited_cards(draft)["report"] == "stale"


def test_ordinary_genre_note(isolated_config):
    draft = placed("staleness-tutorial.md")
    payload = uncited_cards.build_uncited_cards(draft)
    assert payload["cards"] == []
    assert payload["standing"] == "ordinary"
    assert payload["note"] == "Uncited prose is ordinary in a tutorial: no cards."


def test_filed_genre_override_reused(isolated_config):
    draft = placed("staleness-tutorial.md")
    assert uncited_cards.filed_genre(draft) is None
    uncited_prose.build_uncited(draft, genre="survey", formats=["md"], write=True)
    assert uncited_cards.filed_genre(draft) == "survey"
    payload = uncited_cards.build_uncited_cards(draft)
    assert payload["cards"]
    assert (payload["genre"], payload["genre_source"]) == ("survey", "--genre")
    assert "--genre" not in payload["command"]


def test_a_genre_filed_from_scope_is_not_an_override(isolated_config):
    draft = placed("staleness-tutorial.md")
    uncited_prose.build_uncited(draft, formats=["md"], write=True)
    assert uncited_cards.filed_genre(draft) is None


def test_a_filed_genre_no_standing_knows_is_ignored(isolated_config):
    draft = placed("staleness-tutorial.md")
    path = review.report_path(draft, "uncited", "json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"genre": "poem", "genre_source": "--genre"}), encoding="utf-8")
    assert uncited_cards.filed_genre(draft) is None


def test_an_explicit_genre_wins_over_the_filed_one(isolated_config):
    draft = placed("staleness-tutorial.md")
    uncited_prose.build_uncited(draft, genre="survey", formats=["md"], write=True)
    payload = uncited_cards.build_uncited_cards(draft, genre="tutorial")
    assert (payload["genre"], payload["cards"]) == ("tutorial", [])


def test_search_and_accept_commands(isolated_config):
    draft = placed("survey.md")
    card = uncited_cards.build_uncited_cards(draft)["cards"][0]
    assert card["search"] == shlex.join(
        [
            "python",
            "-m",
            "chitragupta.draft",
            "retrieve",
            "search",
            card["sentence"],
            "--unit",
            "passage",
        ]
    )
    assert card["accept"] == _accept.accept_command(draft, [card["id"]])


def test_a_sentence_over_the_query_cap_has_no_search(isolated_config):
    long = "Twins " + "drift " * 83 + "far away."
    assert len(long) == _uncited_cards.MAX_QUERY + 1
    draft = a_draft(f"# Twins\n\n{long}\n")
    card = uncited_cards.build_uncited_cards(draft)["cards"][0]
    assert card["search"] is None
    assert card["accept"] == _accept.accept_command(draft, [card["id"]])


def test_latex_flag(isolated_config):
    draft = placed("trust-chapter.tex")
    payload = uncited_cards.build_uncited_cards(draft)
    assert payload["latex"] is True
    assert payload["cards"]


def test_line_cards_are_the_block_holding_the_line(isolated_config):
    draft = placed("survey.md")
    payload = uncited_prose.build_uncited(draft, line=17)
    assert [card["line"] for card in payload["cards"]] == [16]
    assert payload["cards"][0]["state"] == "bare"


def test_a_line_outside_any_block_has_no_cards(isolated_config):
    draft = placed("survey.md")
    assert uncited_prose.build_uncited(draft, line=15)["cards"] == []


def test_every_finding_lies_in_a_block_so_no_line_falls_back(isolated_config):
    for name in ("survey.md", "trust-chapter.tex", "staleness-chapter.md"):
        draft = placed(name)
        found = uncited_prose.build_uncited(draft)["findings"]
        for finding in found:
            cards = uncited_prose.build_uncited(draft, line=finding["line"])["cards"]
            assert (finding["id"], finding["line"]) in {(c["id"], c["line"]) for c in cards}


def test_line_cards_are_never_filed(isolated_config):
    draft = placed("survey.md")
    payload = uncited_prose.build_uncited(draft, line=17, formats=["md"], write=True)
    assert payload["cards"]
    filed = json.loads(review.report_path(draft, "uncited", "json").read_text("utf-8"))
    assert "cards" not in filed


def test_without_line_there_are_no_cards(isolated_config):
    draft = placed("survey.md")
    assert "cards" not in uncited_prose.build_uncited(draft)
