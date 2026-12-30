from chitragupta.cli import review as review_main
from chitragupta.cli.review.results import render_text
from chitragupta.core import config, review
from chitragupta.core.review.uncited_prose import build_uncited
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.kits.draft import drafted_as


def _check(aid, **over):
    return {
        "aid": aid,
        "said": None,
        "modified": None,
        "read": None,
        "stale": False,
        "slow": False,
        "needs": None,
        "chosen": None,
        "files": {},
        "findings": [],
        "authors": [],
        **over,
    }


PAYLOAD = {
    "draft": "content/drafts/dt/survey.md",
    "checks": [
        _check("support", slow=True, said="1 claim scored.", modified="2026-12-01T10:00:00Z"),
        _check("coverage", needs="No search is recorded."),
        _check(
            "uncited",
            said="1 of 2 sentences cites nothing.",
            modified="2026-12-02T10:00:00Z",
            stale=True,
            chosen="Filed with a chosen genre.",
            findings=[
                {
                    "id": "a",
                    "line": 3,
                    "section": "A",
                    "citekey": "sample_dt_sync_2023",
                    "text": "Two\nlines.",
                    "note": "its paragraph cites nothing",
                },
                {
                    "id": "b",
                    "line": None,
                    "section": None,
                    "citekey": None,
                    "text": "You",
                    "note": None,
                },
            ],
        ),
    ],
    "others": [
        {"kind": "retention", "modified": "2026-11-03T10:00:00Z", "stale": True, "files": {}},
    ],
}


def test_results_is_a_verb_not_an_aid():
    assert "results" not in review.AIDS
    assert "results" in review_main.VERBS


def test_the_text_gives_each_check_its_sentence_and_age():
    assert render_text(PAYLOAD) == (
        "Checks of content/drafts/dt/survey.md, from the reports on disk. Nothing was run.\n"
        "\n"
        "  support (slow): 1 claim scored. (filed 2026-12-01)\n"
        "  coverage: Not run yet.\n"
        "      No search is recorded.\n"
        "  uncited: 1 of 2 sentences cites nothing. (filed 2026-12-02, older than the draft)\n"
        "      Filed with a chosen genre.\n"
        "      line 3, § A, [@sample_dt_sync_2023]\n"
        "      > Two lines.\n"
        "      its paragraph cites nothing\n"
        "      > You\n"
        "\n"
        "Also filed, by no check of this draft:\n"
        "  retention (filed 2026-11-03, older than the draft)\n"
        "\n"
        "Each report is evidence for you to weigh, never a verdict.\n"
    )


def test_the_text_renders_from_its_payload(tmp_path, monkeypatch):
    assert_renders_from_its_payload(render_text, PAYLOAD, tmp_path, monkeypatch)


def test_json_and_text_say_the_same(isolated_config, capsys):
    draft = drafted_as("# A\n\nPenguins swim.\n")
    build_uncited(draft, formats=["md"], write=True)
    capsys.readouterr()
    document = assert_same_dict("review results", [str(draft), "--aid", "uncited"], capsys)
    assert document["verb"] == "review results"
    assert document["checks"][5]["findings"][0]["text"] == "Penguins swim."


def test_an_unknown_check_exits_two(isolated_config, capsys):
    draft = drafted_as("# A\n")
    assert review_main.main(["results", str(draft), "--aid", "nope"]) == 2
    assert "no nope check" in capsys.readouterr().err
    assert review_main.main(["results", str(config.DRAFTS_DIR / "none.md")]) == 1


def test_a_readers_check_gives_the_age_of_its_oldest_read():
    said = "Mine: 1 wording."
    check = _check(
        "reader", said=said, modified="2026-12-09T10:00:00Z", read="2026-12-01T10:00:00Z"
    )
    current, old = ({**check, "stale": stale} for stale in (False, True))
    text = render_text({**PAYLOAD, "checks": [current, old], "others": []})
    assert "  reader: Mine: 1 wording. (read 2026-12-01)\n" in text
    assert "  reader: Mine: 1 wording. (read 2026-12-01, stale for at least one card)\n" in text


def test_a_reader_report_with_no_time_on_record_gives_the_files():
    check = _check("reader", said="Mine: 1 wording.", modified="2026-12-09T10:00:00Z", stale=True)
    text = render_text({**PAYLOAD, "checks": [check], "others": []})
    assert "(filed 2026-12-09, stale for at least one card)\n" in text
