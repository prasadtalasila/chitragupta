import json
import os

import pytest

from chitragupta.core import config, review
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import check as style_check
from chitragupta.core.mtime import iso_at
from chitragupta.core.profile.cards import build_card_delete
from chitragupta.core.review import _reader_filed, _reader_run, agenda
from chitragupta.core.review.results_view import _shape
from chitragupta.core.review._report_files import report_files
from chitragupta.core.review.activity import build_activity
from chitragupta.core.review.agenda import _item
from chitragupta.core.review.results_view import build_results
from tests.core.review.reader_kit import (
    draft,
    uses_freely,
    why_settled,
    CARD,
    DRAFT,
    KEY,
    correction,
    made_card,
    read_as,
    report_json,
    shown,
    wording,
)
from tests.document_schemas import assert_matches_schema

READER = ("reader-correction", "reader-wording")
OLD = "2026-01-02T03:04:05+00:00"


@pytest.fixture(autouse=True)
def no_prose_findings(monkeypatch):
    nothing = {"findings": [], "vale_error": None}
    monkeypatch.setattr(style_check, "check", lambda *_args, **_kwargs: nothing)


def listed(draft, **asked):
    return agenda.build_agenda(draft, formats=["md"], **asked)


def items(draft, **asked):
    return [item for item in listed(draft, **asked)["items"] if item["class"] in READER]


def result(draft, aid=None):
    return next(c for c in build_results(draft, aid=aid)["checks"] if c["aid"] == "reader")


def on_file(draft):
    return next(report for report in report_files(draft) if report["kind"] == "reader")


def markdown(draft):
    return review.report_path(draft, "agenda").read_text(encoding="utf-8")


def markdown_of(draft):
    listed(draft)
    return markdown(draft)


def older(path, seconds=100):
    then = path.stat().st_mtime - seconds
    os.utime(path, (then, then))


def test_a_correction_outranks_an_unsupported_claim_and_wording_is_last(draft):
    read_as(draft, [wording(), correction()])
    weak = {"id": "p1", "line": 5, "citekey": KEY, "claim": "The state machine waits."}
    review.write_json(draft, "provenance", {"findings": [{**weak, "band": "weak"}]})
    review.write_json(draft, "quotation", {"findings": [{"id": "q", "citekey": KEY, "quote": "x"}]})
    assert [item["class"] for item in listed(draft)["items"]] == [
        "reader-correction",
        "unsupported-claim",
        "misquoted",
        "reader-wording",
    ]
    assert _item.CLASSES[4] == "reader-correction" and _item.CLASSES[-1] == "reader-wording"


def test_an_item_is_the_finding_as_it_was_filed(draft):
    found = read_as(draft, [wording(), correction()])["findings"]
    right, unclear = items(draft)
    assert [right["id"], unclear["id"]] == [found[1]["id"], found[0]["id"]]
    assert unclear["detail"].pop("also_flagged", None) is None
    assert unclear["detail"] == {
        "cards": ["mine"],
        "term": "broker",
        "sense": None,
        "quote": "a message broker",
        "why": "New to this reader.",
        "fix": "a relay",
    }
    assert (unclear["section"], unclear["line"]) == ("Cost", found[0]["line"])
    assert unclear["citekey"] is None
    assert unclear["summary"] == "`broker: New to this reader.`"
    assert right["summary"] == "`926 bit/s: It is 920.`"
    assert "    *read as mine*" in markdown(draft)


def test_a_summary_is_cut_to_eighty_characters_and_keeps_some_of_the_reason(draft):
    quote = "A cold-path report should not be reading a message broker"
    read_as(draft, [correction(quote, why="No. " * 60)])
    text = items(draft)[0]["summary"].strip("`")
    assert len(text) == 80 and text.startswith("A cold-path report") and "No. No." in text


def test_no_reader_item_is_ever_unattended(draft):
    read_as(draft, [wording(), correction()])
    assert [item["unattended"] for item in items(draft)] == [False, False]
    assert listed(draft)["objective_class_count"] == 0


def test_accepting_an_item_settles_its_card_and_unaccepting_opens_it(draft):
    read_as(draft, [wording(), correction()])
    ids = [item["id"] for item in items(draft)]
    assert items(draft, accept=ids) == []
    assert why_settled(shown(draft)) == dict.fromkeys(ids, "dismissed")
    assert [item["id"] for item in items(draft, unaccept=ids)] == ids
    assert shown(draft)["settled"] == {}


def test_one_correction_found_by_two_readers_is_one_item(draft):
    made_card("other")
    read_as(draft, [correction()])
    read_as(draft, [correction(why="Worked again.")], card="other")
    (item,) = items(draft)
    assert item["detail"]["cards"] == ["mine", "other"]
    assert "    *read as mine, other*" in markdown(draft)


def test_wording_two_readers_cannot_follow_is_an_item_for_each(draft):
    made_card("other")
    read_as(draft, [wording()])
    read_as(draft, [wording()], card="other")
    assert [item["detail"]["cards"] for item in items(draft)] == [["mine"], ["other"]]


def test_a_known_term_is_no_item(draft):
    read_as(draft, [wording(), wording("state machine", "FSM")])
    uses_freely("broker")
    assert [item["detail"]["term"] for item in items(draft)] == ["FSM"]


def test_a_finding_whose_place_is_gone_is_no_item(draft):
    read_as(draft, [wording(), correction()])
    draft.write_text(DRAFT.replace("926 bit/s", "920 bit/s"), encoding="utf-8")
    assert [item["class"] for item in items(draft)] == ["reader-wording"]


def test_a_finding_naming_a_paper_that_left_the_ledger_is_no_item(draft, ledger_con):
    read_as(draft, [wording(fix=f"as [@{KEY}] says"), correction()])
    ledger_con.execute("DELETE FROM items")
    ledger_con.commit()
    assert [item["class"] for item in items(draft)] == ["reader-correction"]
    check = result(draft, "reader")
    assert check["said"] == (
        "Mine: 0 wording, 1 correction. "
        "1 finding is not shown: it names a paper the ledger does not hold."
    )
    assert [found["text"] for found in check["findings"]] == ["926 bit/s"]


def test_a_ledger_nobody_can_read_hides_what_names_a_paper_and_breaks_nothing(draft):
    read_as(draft, [wording(fix=f"as [@{KEY}] says"), correction()])
    config.LEDGER_PATH.write_bytes(b"not a database, and long enough to be refused" * 40)
    assert result(draft)["said"].startswith("Mine: 0 wording, 1 correction. 1 finding is")
    kept = _reader_filed.open_now(draft, json.loads(report_json(draft).read_text("utf-8")))[0]
    assert [found["kind"] for found in kept] == ["correction"]


@pytest.mark.parametrize("card", ["gone", "unreadable"])
def test_a_card_that_cannot_be_used_leaves_its_findings_listed(draft, card):
    read_as(draft, [wording(), correction()])
    if card == "gone":
        build_card_delete("mine")
    else:
        made_card("mine", "\n")
    assert [item["class"] for item in items(draft)] == list(READER)
    check = result(draft, "reader")
    assert check["said"] == "mine: 1 wording, 1 correction."
    assert check["stale"] is True and len(check["findings"]) == 2


REASON = "reader findings not compared: a read-through needs an agent"
RUN = {"id": "v", "line": 9, "citekey": KEY, "severity": "short", "tier": "exact"}


def rechecked(draft, tmp_path, before, between):
    before()
    review.write_json(draft, "verbatim", {"findings": [{**RUN, "draft_text": "10 MB a day"}]})
    path = tmp_path / "before.agenda.json"
    path.write_text(json.dumps(listed(draft)), encoding="utf-8")
    between()
    return agenda.build_agenda_recheck(draft, path, formats=["md"])


READ_WHEN = {
    "neither": (False, False),
    "both": (True, False),
    "now": (False, True),
    "baseline": (True, None),
}


@pytest.mark.parametrize("when", READ_WHEN)
def test_a_recheck_leaves_the_reader_out_and_names_no_failed_aid(draft, tmp_path, aid_stubs, when):
    first, then = READ_WHEN[when]

    def before():
        if first:
            read_as(draft, [wording(), correction()])

    def between():
        if then:
            read_as(draft, [wording(), correction()])
        if then is None:
            report_json(draft).unlink()

    found = rechecked(draft, tmp_path, before, between)
    assert found["not_refreshed"] == [] and found["refresh_errors"] == {}
    assert (found["objective_before"], found["objective_after"]) == (1, 0)
    assert (found["objective_delta"], found["objective_new"]) == (-1, 0)
    assert [item["class"] for item in found["resolved"]] == ["verbatim-run"]
    assert found["persisting"] == found["new"] == found["accepted"] == []
    assert found["notes"].count(REASON) == (when != "neither")
    assert_matches_schema(json.loads(json.dumps(found)))


def test_a_draft_never_read_says_not_run(draft):
    assert items(draft) == []
    assert "- Reader read-through: not run" in markdown(draft)


def test_a_reader_report_nobody_can_read_is_not_run_with_its_reason(draft):
    read_as(draft, [wording()])
    report_json(draft).write_text("{", encoding="utf-8")
    assert items(draft) == []
    assert "- Reader read-through: not run -- " in markdown(draft)
    assert on_file(draft)["stale"] is False


def test_the_agenda_with_a_reader_report_matches_its_schema(draft):
    read_as(draft, [wording(), wording("message broker", "message"), correction()])
    found = listed(draft)
    assert any("also_flagged" in item["detail"] for item in found["items"])
    assert_matches_schema(json.loads(json.dumps(found)))


ATTACK = r"\directlua{os.exit()} ``` `x`{=latex}"


def test_what_a_reader_wrote_is_inert_in_the_agendas_report(draft):
    read_as(draft, [wording(term=ATTACK, why=ATTACK), correction(why=ATTACK)])
    whole = json.loads(report_json(draft).read_text(encoding="utf-8"))
    whole["findings"][0]["id"] = f"a`{ATTACK}"
    report_json(draft).write_text(json.dumps(whole), encoding="utf-8")
    first = items(draft)[1]["id"]
    for accepted in ((), (first,)):
        listed(draft, accept=accepted)
        lines = [line for line in markdown(draft).split("\n") if "directlua" in line]
        assert lines
        for line in lines:
            assert "\\directlua" not in "".join(line.split("````")[::2])


def test_the_checks_count_each_cards_findings(draft):
    made_card("other", CARD.replace("# Mine", "# Theirs"))
    read_as(draft, [wording()])
    read_as(draft, [wording(), wording("cheap", term=None), correction()], card="other")
    check = result(draft)
    assert check["said"] == "Mine: 1 wording, 0 corrections. Theirs: 2 wording, 1 correction."
    assert (check["findings"], check["slow"], check["stale"]) == ([], True, False)
    assert set(check["files"]) == {"md", "json"}


def test_a_check_finding_says_why_in_the_readers_words(draft):
    filed = read_as(draft, [wording(), correction()])["findings"]
    found = result(draft, "reader")["findings"]
    assert [(f["id"], f["text"], f["note"]) for f in found] == [
        (filed[0]["id"], "a message broker", "Wording: New to this reader."),
        (filed[1]["id"], "926 bit/s", "Correction: It is 920."),
    ]
    assert [(f["line"], f["section"], f["citekey"]) for f in found] == [
        (filed[0]["line"], "Cost", None),
        (filed[1]["line"], "Cost", None),
    ]


def test_one_error_two_readers_found_is_counted_for_each_and_listed_once(draft):
    made_card("other", CARD.replace("# Mine", "# Other"))
    read_as(draft, [correction()])
    read_as(draft, [correction()], card="other")
    check = result(draft, "reader")
    assert check["said"] == "Mine: 0 wording, 1 correction. Other: 0 wording, 1 correction."
    (found,) = check["findings"]
    assert found["note"] == "Correction found by Mine, Other: It is 920."


def test_two_cards_of_one_title_are_told_apart_by_name_in_counts_and_findings(draft):
    made_card("other")
    read_as(draft, [wording()])
    read_as(draft, [wording()], card="other")
    check = result(draft, "reader")
    assert check["said"] == (
        "Mine (mine): 1 wording, 0 corrections. Mine (other): 1 wording, 0 corrections."
    )
    assert [found["note"].partition(":")[0] for found in check["findings"]] == [
        "Wording found by Mine (mine)",
        "Wording found by Mine (other)",
    ]


def test_a_title_shared_with_a_card_that_read_nothing_takes_the_name_too(draft):
    made_card("other")
    read_as(draft, [wording()])
    check = result(draft, "reader")
    assert check["said"] == "Mine (mine): 1 wording, 0 corrections."
    assert check["findings"][0]["note"] == "Wording: New to this reader."


def test_a_settled_or_gone_finding_is_not_listed_among_the_checks(draft):
    said = [wording(), wording("cheap", term=None), wording("machine", "FSM"), correction()]
    found = read_as(draft, said)["findings"]
    uses_freely("broker")
    listed(draft, accept=[found[3]["id"]])
    draft.write_text("# New\n\n" + DRAFT.replace("cheap", "dear"), encoding="utf-8")
    check = result(draft, "reader")
    assert check["said"] == "Mine: 1 wording, 0 corrections, 2 settled."
    (left,) = check["findings"]
    assert (left["id"], left["line"]) == (found[2]["id"], found[2]["line"] + 2)
    assert (left["section"], check["stale"]) == ("Cost", True)


def test_a_read_that_found_nothing_is_no_clean_bill(draft):
    read_as(draft, [])
    assert result(draft)["said"] == (
        "Mine: 0 wording, 0 corrections. That is not a verdict on the draft."
    )


def test_a_row_an_older_release_could_not_have_filed_says_to_run_it_again(draft):
    read_as(draft, [wording()])
    whole = json.loads(report_json(draft).read_text(encoding="utf-8"))
    del whole["findings"][0]["why"]
    report_json(draft).write_text(json.dumps(whole), encoding="utf-8")
    assert result(draft)["said"] == "Filed by an older version. Run it again."
    assert items(draft) == []


@pytest.mark.parametrize("field", _shape.needed("reader"))
def test_each_field_the_sentence_counts_is_needed(draft, field):
    read_as(draft, [wording()])
    whole = json.loads(report_json(draft).read_text(encoding="utf-8"))
    del whole[field]
    report_json(draft).write_text(json.dumps(whole), encoding="utf-8")
    assert result(draft)["said"] == "Filed by an older version. Run it again."


def flags(draft):
    aid = listed(draft)["sources"]["aids"]["reader"]["stale"]
    (row,) = build_activity()["rows"]
    return aid, on_file(draft)["stale"], result(draft)["stale"], row["stale_reports"] == 1


def test_a_report_is_stale_when_any_part_is_though_its_file_is_new(draft):
    dossier.init(draft, "survey")
    read_as(draft, [wording()], section="Cost")
    assert flags(draft) == (False, False, False, False)
    draft.write_text(DRAFT + "\nMore.\n", encoding="utf-8")
    older(draft)
    listed(draft)
    read_as(draft, [], section="Other")
    assert flags(draft) == (True, True, True, True)
    assert "read, **stale** (for at least one card; `review reader` says why)" in markdown(draft)


def test_a_draft_saved_again_with_the_same_words_leaves_the_report_current(draft):
    dossier.init(draft, "survey")
    read_as(draft, [wording()])
    for path in (report_json(draft), review.report_path(draft, "reader")):
        older(path)
    listed(draft)
    assert flags(draft) == (False, False, False, False)


def test_a_changed_card_makes_the_report_stale(draft):
    dossier.init(draft, "survey")
    read_as(draft, [wording()])
    made_card("mine", CARD + "- relay\n")
    listed(draft)
    assert flags(draft) == (True, True, True, True)


def test_another_cards_read_changes_the_entry_and_leaves_the_age(draft):
    made_card("other")
    read_as(draft, [])
    _reader_run.record(draft, {("mine", None, None): OLD})
    for path in (report_json(draft), review.report_path(draft, "reader")):
        older(path)
    first = on_file(draft)
    read_as(draft, [], card="other")
    second = on_file(draft)
    assert first["modified"] != second["modified"] == iso_at(report_json(draft))
    assert first["read"] == second["read"] == "2026-01-02T03:04:05Z"
    check = result(draft)
    assert (check["modified"], check["read"]) == (second["modified"], second["read"])


def test_only_a_reader_report_says_when_it_was_read(draft):
    read_as(draft, [])
    review.write_json(draft, "uncited", {"findings": []})
    assert {r["kind"] for r in report_files(draft) if r["read"]} == {"reader"}
    assert {c["aid"] for c in build_results(draft)["checks"] if c["read"]} == {"reader"}


@pytest.mark.parametrize("when", ["yesterday", None])
def test_a_part_with_no_time_on_record_has_no_age(draft, when):
    read_as(draft, [])
    times = dict.fromkeys(_reader_run.last(draft), when) if when else {}
    _reader_run.record(draft, times)
    found = on_file(draft)
    assert (found["read"], found["stale"]) == (None, False)
    assert found["modified"] == iso_at(report_json(draft))


HIDDEN = "2 findings are not shown: each names a paper the ledger does not hold."


@pytest.mark.parametrize("lost", ["gone", "unreadable"])
def test_what_is_hidden_is_counted_in_the_check_and_on_the_agenda(draft, ledger_con, lost):
    named = f"as [@{KEY}] says"
    read_as(draft, [wording(fix=named), correction(fix=named)])
    assert "not shown" not in result(draft)["said"] + markdown_of(draft)
    assert listed(draft)["notes"] == []
    ledger_con.execute("DELETE FROM items")
    ledger_con.commit()
    if lost == "unreadable":
        config.LEDGER_PATH.write_bytes(b"not a database, and long enough to be refused" * 40)
        said = "2 findings are not shown: each names a paper, and the ledger cannot be read."
    else:
        said = HIDDEN
    assert result(draft)["said"] == (
        f"Mine: 0 wording, 0 corrections. {said} That is not a verdict on the draft."
    )
    if lost == "unreadable":
        return
    found = listed(draft)
    assert found["notes"] == [said] and found["items"] == []
    assert f"- Reader read-through: read. {said}" in markdown(draft)


def test_a_report_with_no_part_or_a_draft_not_utf_8_goes_by_file_time(draft):
    read_as(draft, [])
    whole = json.loads(report_json(draft).read_text(encoding="utf-8"))
    report_json(draft).write_text(json.dumps({**whole, "parts": []}), encoding="utf-8")
    assert on_file(draft)["stale"] is False
    report_json(draft).write_text(json.dumps(whole), encoding="utf-8")
    draft.write_bytes(b"\xff")
    for path in (report_json(draft), review.report_path(draft, "reader")):
        older(path)
    assert on_file(draft)["stale"] is True
