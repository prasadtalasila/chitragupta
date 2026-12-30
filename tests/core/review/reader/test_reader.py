import json
import os
import re
import threading

import pytest

from chitragupta.core import _file_lock, config, review
from chitragupta.core.clock import utc_instant
from chitragupta.core.draft.dossier import READER_JSON, _versions, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier.archive import bundle_members
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.policy import scope
from chitragupta.core.profile.cards import build_card_copy, build_card_delete, build_card_knows
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused, WriterBusy
from chitragupta.core.review import _reader_run, reader
from chitragupta.core.review.feedback import MAX_TEXT
from chitragupta.core.review.agenda import _accept, build_agenda
from chitragupta.core.review.reader import build_reader, build_reader_brief
from chitragupta.core.review.handoff import discard
from chitragupta.core.review.reader.saved import saved_since
from chitragupta.core.review.results_view import build_results
from tests.conftest import add_citable
from tests.core.review.reader_kit import (
    draft,
    CARD,
    DRAFT,
    KEY,
    correction,
    hand_over,
    handoff,
    made_card,
    made_draft,
    quotes_of,
    read_as,
    report_json,
    shown,
    wording,
)
from tests.document_schemas import assert_matches_schema
from tests.kits.book import write_unit_glossary

SOLD = "A second one here."


@pytest.fixture(autouse=True)
def corpus(ledger_con):
    add_citable(ledger_con, KEY, title=KEY)
    made_card()


def dismiss(draft, *ids):
    _accept.write(draft, [{"id": each} for each in ids], "command")


def filed(draft):
    return json.loads(report_json(draft).read_text(encoding="utf-8"))


def test_a_hand_over_is_checked_filed_and_deleted(draft):
    found = read_as(draft, [wording(), correction()])
    assert [f["kind"] for f in found["findings"]] == ["wording", "correction"]
    assert [f["card"] for f in found["findings"]] == ["mine", "mine"]
    assert not handoff(draft).exists()
    assert filed(draft)["findings"] == found["findings"]
    assert found["written"]["json"] == str(report_json(draft))
    assert_matches_schema(json.loads(json.dumps(found)))
    assert "926 bit/s" in review.report_path(draft, "reader").read_text(encoding="utf-8")
    assert found["states"][0]["stale"] is False


def test_the_report_names_the_draft_its_lines_and_spans_are_in(draft):
    read_as(draft, [wording()])
    assert shown(draft)["fingerprint"] == fingerprint([draft])
    draft.write_text(DRAFT + "More.\n", encoding="utf-8")
    assert shown(draft)["fingerprint"] == fingerprint([draft])
    assert "fingerprint" not in filed(draft)


def test_a_findings_line_is_its_quotes_in_the_report_the_list_and_the_agenda():
    text = "# T\n\n## A\n\nOne sentence that\nruns on to\na late word.\n"
    draft = made_draft(text)
    one = read_as(draft, [wording("late word", term="late")])["findings"][0]
    assert (one["line"], one["span"]["from_line"]) == (7, 5)
    assert "**line 7**" in review.report_path(draft, "reader").read_text(encoding="utf-8")
    draft.write_text("Before.\n\n" + text, encoding="utf-8")
    moved = shown(draft)["findings"][0]
    assert (moved["id"], moved["line"], moved["span"]["from_line"]) == (one["id"], 9, 7)
    rows = build_agenda(draft, formats=("md",))["items"]
    assert [(row["line"], row["section"]) for row in rows if row["id"] == one["id"]] == [(9, "A")]
    found = build_results(draft, aid="reader")["checks"]
    listed = next(each for each in found if each["aid"] == "reader")["findings"]
    assert [row["line"] for row in listed] == [9]


def test_the_nearest_of_two_places_alike_is_judged_by_the_quotes_line():
    twice = "One long sentence\nwith a late word."
    draft = made_draft(f"# T\n\n{twice}\n")
    one = read_as(draft, [wording("late word", term="late")])["findings"][0]
    draft.write_text(f"# T\n\n{twice}\n\n{twice}\n", encoding="utf-8")
    assert shown(draft)["findings"][0]["line"] == one["line"] == 4


def test_a_card_is_as_old_as_its_oldest_part_and_as_new_as_its_newest(draft):
    read_as(draft, [wording()])
    read_as(draft, [wording("cheap", term=None)], section="Money")
    one, two = "2026-12-01T00:00:00+00:00", "2026-12-02T00:00:00+00:00"
    _reader_run.record(draft, {("mine", None, None): one, ("mine", "Money", 1): two})
    (state,) = shown(draft)["states"]
    assert (state["read"], state["latest"]) == (one, two)
    _reader_run.record(draft, {})
    (state,) = shown(draft)["states"]
    assert (state["read"], state["latest"]) == (None, None)


def test_the_draft_is_never_changed(draft):
    before = draft.read_bytes()
    read_as(draft, [wording()])
    assert draft.read_bytes() == before


@pytest.mark.parametrize(
    ("data", "word"),
    [
        (b"{", "not JSON"),
        (b'"\xff"', "not JSON"),
        (b"[" * 200_000, "not JSON"),
        (b" " * (reader.MAX_FILE + 1), "too long"),
        (b"[]", "one object"),
        (b"{}", "`findings`"),
        (b'{"findings": {}}', "`findings`"),
        (b'{"findings": [], "glossary": 3}', "`glossary`"),
        (b'{"findings": [], "section": 3}', "`section`"),
        (b'{"findings": [], "line": true}', "`line`"),
        (b'{"findings": [], "line": "3"}', "`line`"),
        (b'{"findings": [], "card": 3}', "`card`"),
        (b'{"findings": [], "section": "Nowhere"}', "No section"),
    ],
)
def test_a_malformed_hand_over_is_deleted_and_leaves_the_report(draft, data, word):
    read_as(draft, [wording()])
    before = report_json(draft).read_bytes()
    handoff(draft).write_bytes(data)
    with pytest.raises(UsageRefused, match=word):
        build_reader(draft, card="mine")
    assert not handoff(draft).exists()
    assert report_json(draft).read_bytes() == before


def test_a_symlinked_hand_over_is_read_and_only_the_link_goes(draft, tmp_path):
    real = tmp_path / "mine.json"
    real.write_text(json.dumps({"findings": [wording()]}), encoding="utf-8")
    try:
        os.symlink(real, handoff(draft))
    except OSError:
        pytest.skip("no symlinks here")
    assert len(build_reader(draft, card="mine", formats=("md",))["findings"]) == 1
    assert real.is_file() and not os.path.lexists(handoff(draft))


def test_a_refusal_before_the_hand_over_is_taken_leaves_it(draft):
    hand_over(draft, [wording()])
    with pytest.raises(NotFound):
        build_reader(draft, card="nobody")
    assert handoff(draft).is_file()
    draft.write_bytes(b"\xff")
    with pytest.raises(UsageRefused, match="UTF-8"):
        build_reader(draft, card="mine")
    assert handoff(draft).is_file()


def test_no_card_takes_no_hand_over(draft):
    read_as(draft, [wording()])
    hand_over(draft, [correction()])
    assert quotes_of(shown(draft)) == ["a message broker"]
    assert handoff(draft).is_file()


def test_one_finding_left_out_leaves_the_others(draft):
    found = read_as(
        draft, [wording("nowhere"), "text", wording(why="See [@made_up_2024]."), correction()]
    )
    assert quotes_of(found) == ["926 bit/s"]
    assert [line.split(":")[0] for line in found["dropped"]] == [
        f"Finding {n} of those given was left out" for n in (1, 2, 3)
    ]


MADE_UP = wording(why="See [@made_up_2024].")
LINE = {"term": "log", "unit": "ch-none", "sentence": "x", "definition": "y"}


@pytest.mark.parametrize(
    ("lines", "said"),
    [
        (0, None),
        (1, "1 glossary line handed over with them was not filed either."),
        (3, "3 glossary lines handed over with them were not filed either."),
    ],
)
def test_a_refused_hand_over_counts_the_glossary_lines_lost_with_it(draft, lines, said):
    with pytest.raises(UsageRefused) as refused:
        read_as(draft, [wording("nowhere")], glossary=[LINE] * lines)
    found = [row.strip() for row in str(refused.value).split("\n") if "not filed either" in row]
    assert found == ([said] if said else [])


def test_a_hand_over_whose_findings_are_all_left_out_files_nothing_and_says_why(draft):
    read_as(draft, [wording(), correction()])
    before = {p.name: p.read_bytes() for p in report_json(draft).parent.iterdir()}
    with pytest.raises(UsageRefused) as refused:
        read_as(draft, [wording("nowhere"), MADE_UP], glossary=[LINE])
    said = str(refused.value).split("\n")
    assert "nothing was filed" in said[0] and "no report was changed" in said[0]
    assert "not filed either" in said[1]
    assert [line.split(":")[0].strip() for line in said[2:]] == [
        "Finding 1 of those given was left out",
        "Finding 2 of those given was left out",
        "Glossary line 1 of those given was left out",
    ]
    assert "made_up_2024" in said[3]
    assert {p.name: p.read_bytes() for p in report_json(draft).parent.iterdir()} == before
    assert not handoff(draft).exists()
    assert quotes_of(shown(draft)) == ["a message broker", "926 bit/s"]


def test_a_first_reading_whose_findings_are_all_left_out_makes_no_report(draft):
    with pytest.raises(UsageRefused, match="nothing was filed"):
        read_as(draft, [wording("nowhere")])
    assert not report_json(draft).exists()


def test_the_reasons_of_a_refused_hand_over_fit_in_the_agents_output(draft):
    many = [correction(f"no {n}", why=f"See [@{'x' * 500}_2024].") for n in range(200)]
    with pytest.raises(UsageRefused) as refused:
        read_as(draft, many)
    said = str(refused.value)
    assert len(said.encode()) < 16_000
    assert said.endswith("and 140 more")


def test_a_hand_over_with_no_finding_is_a_clean_reading_and_is_filed(draft):
    read_as(draft, [wording()])
    found = read_as(draft, [])
    assert found["findings"] == [] and filed(draft)["findings"] == []


@pytest.mark.parametrize("key", ["why", "fix", "rule", "term"])
def test_a_finding_with_a_text_over_the_limit_is_left_out(draft, key):
    found = read_as(
        draft,
        [correction(), wording(**{key: "x" * (MAX_TEXT + 1)}), wording(**{key: "x" * MAX_TEXT})],
    )
    assert len(quotes_of(found)) == 2
    (why,) = found["dropped"]
    assert f"its `{key}` is longer than {MAX_TEXT} characters" in why


def test_a_hand_over_for_another_card_is_refused_and_left(draft):
    made_card("other")
    read_as(draft, [wording()], card="other")
    before = report_json(draft).read_bytes()
    hand_over(draft, [correction()], card="mine")
    given = handoff(draft).read_bytes()
    with pytest.raises(UsageRefused, match="written for the card `mine`, not `other`"):
        build_reader(draft, card="other", formats=("md",))
    assert handoff(draft).read_bytes() == given
    assert report_json(draft).read_bytes() == before
    found = build_reader(draft, card="mine", formats=("md",))
    assert quotes_of(found, "mine") == ["926 bit/s"]
    assert not handoff(draft).exists()


def test_a_hand_over_that_names_no_card_goes_to_the_one_asked_for(draft):
    hand_over(draft, [wording()], card=None)
    assert quotes_of(build_reader(draft, card="mine", formats=("md",))) == ["a message broker"]


def test_the_first_twenty_wording_findings_are_kept_and_the_rest_said():
    lines = "\n\n".join(f"Word{n} is new." for n in range(25))
    draft = made_draft(f"# T\n\n{lines}\n")
    said = [wording(f"Word{n}", term=f"Word{n}") for n in range(25)]
    found = read_as(draft, [wording("nowhere"), *said, correction("Word3")])
    assert quotes_of(found) == [*(f"Word{n}" for n in range(20)), "Word3"]
    assert found["dropped"][-1] == ("5 more wording findings left out: a read keeps its first 20.")


def test_a_repeat_in_one_hand_over_is_left_out(draft):
    found = read_as(draft, [wording(), wording("cold-path report")])
    assert quotes_of(found) == ["a message broker"]
    assert "the same as one before it" in found["dropped"][0]


def test_a_repeat_does_not_reopen_a_dismissed_finding(draft):
    one = read_as(draft, [wording()])["findings"][0]["id"]
    dismiss(draft, one)
    found = read_as(draft, [wording("cold-path report"), wording()])
    assert [f["id"] for f in found["findings"]] == [one]
    assert found["settled"] == {one: "dismissed"}


def test_a_second_card_adds_a_part_and_keeps_the_first(draft):
    made_card("other")
    read_as(draft, [wording()])
    found = read_as(draft, [correction()], card="other")
    assert [p["card"] for p in found["parts"]] == ["mine", "other"]
    assert (quotes_of(found, "mine"), quotes_of(found, "other")) == (
        ["a message broker"],
        ["926 bit/s"],
    )
    again = read_as(draft, [], card="mine")
    assert [p["card"] for p in again["parts"]] == ["mine", "other"]
    assert quotes_of(again) == ["926 bit/s"]


def test_one_error_is_one_id_under_every_card(draft):
    made_card("other")
    first = read_as(draft, [correction("926 bit/s and")])["findings"][0]["id"]
    found = read_as(draft, [correction("926 bit/s")], card="other")
    assert [f["id"] for f in found["findings"]] == [first, first]
    dismiss(draft, first)
    assert shown(draft)["settled"] == {first: "dismissed"}


def test_a_section_read_replaces_only_that_section(draft):
    read_as(draft, [wording(), wording("cheap", term=None), correction(SOLD)])
    found = read_as(draft, [correction()], section="Cost")
    assert sorted(quotes_of(found)) == ["926 bit/s", SOLD]
    assert [p["section"] for p in found["parts"]] == [None, "Cost"]
    assert [f["section"] for f in found["findings"]] == [None, "Cost"]


def test_a_section_read_takes_in_its_subsections_part_and_no_wider_one(draft):
    read_as(draft, [wording("cheap", term=None)], section="Money")
    read_as(draft, [], section="Other")
    found = read_as(draft, [], section="Cost")
    assert [p["section"] for p in found["parts"]] == ["Cost", "Other"]
    assert found["findings"] == []
    found = read_as(draft, [], section="Money")
    assert [p["section"] for p in found["parts"]] == ["Cost", "Money", "Other"]
    assert [p["section"] for p in read_as(draft, [])["parts"]] == [None]


RENAMED = DRAFT.replace("## Other", "## Another")


@pytest.mark.parametrize(("text", "sections"), [(RENAMED, ["Cost", "Other"]), (None, ["Cost"])])
def test_a_part_whose_heading_is_gone_goes_with_its_last_place(draft, text, sections):
    made_card("other")
    read_as(draft, [correction(SOLD)], section="Other")
    read_as(draft, [], card="other", section="Other")
    text = text or RENAMED.replace("second", "third")
    draft.write_text(text, encoding="utf-8")
    found = read_as(draft, [], section="Cost")
    assert [p["section"] for p in found["parts"] if p["card"] == "mine"] == sections
    assert len(filed(draft)["findings"]) == len(sections) - 1
    # Another card's part is not this read's to judge.
    assert [p["section"] for p in found["parts"] if p["card"] == "other"] == ["Other"]


def test_a_dismissed_finding_kept_by_a_read_of_the_new_heading_leaves_the_old_part(draft):
    one = read_as(draft, [correction(SOLD)], section="Other")["findings"][0]["id"]
    dismiss(draft, one)
    draft.write_text(RENAMED, encoding="utf-8")
    found = read_as(draft, [], section="Another")
    assert [p["section"] for p in found["parts"]] == ["Another"]
    assert [(f["id"], f["section"]) for f in found["findings"]] == [(one, "Another")]
    assert found["states"][0]["stale"] is False


TWICE = """# Twins

## One

### Summary

The first is short.

## Two

### Summary

The second is long.
"""


def test_two_sections_with_one_title_are_two_parts(monkeypatch):
    draft = made_draft(TWICE)
    times = iter(f"2026-12-0{n}T10:00:00+00:00" for n in range(1, 9))
    monkeypatch.setattr(reader, "utc_instant", lambda: next(times))
    read_as(draft, [wording("is short", term=None)], section="Summary", line=5)
    draft.write_text(TWICE.replace("first is", "first one is"), encoding="utf-8")
    found = read_as(draft, [wording("is long", term=None)], section="Summary", line=11)
    assert [(p["section"], p["nth"]) for p in found["parts"]] == [("Summary", 1), ("Summary", 2)]
    assert [f["nth"] for f in found["findings"]] == [1, 2]
    assert found["states"][0]["why"] == "draft"
    assert len(found["gone"]) == 1
    assert sorted(_reader_run.last(draft)) == [("mine", "Summary", 1), ("mine", "Summary", 2)]
    text = review.report_path(draft, "reader").read_text(encoding="utf-8")
    assert "the section `Summary`; the section `Summary` (2nd)" in text
    again = read_as(draft, [], section="Summary", line=5)
    assert (again["states"][0]["why"], quotes_of(again)) == (None, ["is long"])


def test_a_sections_gone_findings_go_when_it_is_read_again(draft):
    read_as(draft, [wording("cheap", term=None), correction(SOLD)])
    read_as(draft, [correction()], section="Cost")
    draft.write_text(DRAFT.replace("926", "927").replace("second", "third"), encoding="utf-8")
    assert len(shown(draft)["gone"]) == 2
    found = read_as(draft, [], section="Cost")
    assert [f["quote"] for f in found["findings"]] == [SOLD]


def test_no_hand_over_prints_the_filed_report_and_writes_nothing(draft):
    first = read_as(draft, [wording()])
    folder = report_json(draft).parent
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.iterdir()}
    found = build_reader(draft, card="mine")
    assert found["findings"] == first["findings"]
    assert (found["written"], found["dropped"]) == ({}, [])
    assert "none was waiting" in found["notes"][0]
    assert {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.iterdir()} == before
    assert build_reader(draft)["notes"] == []


def test_no_report_and_no_hand_over_is_not_found(draft):
    with pytest.raises(NotFound, match="No reader has read"):
        build_reader(draft, card="mine")


def test_a_conversation_that_may_only_read_files_a_followed_reading_alone(draft):
    read_as(draft, [wording()])
    hand_over(draft, [correction()])
    found = build_reader(draft, card="mine", formats=("md",), write_scope=scope.READ)
    assert quotes_of(found) == ["a message broker"] and handoff(draft).is_file()
    assert "may not save one for this draft" in found["notes"][0]
    followed = scope.Scope(readings=((draft_relpath(draft), "mine"),))
    found = build_reader(draft, card="mine", formats=("md",), write_scope=followed)
    assert quotes_of(found) == ["926 bit/s"]
    assert not handoff(draft).exists()
    assert quotes_of(shown(draft)) == ["926 bit/s"]


def test_a_conversation_that_writes_another_draft_takes_nothing_in(draft):
    read_as(draft, [wording()])
    hand_over(draft, [correction()])
    held = scope.Scope(draft_relpath(made_draft(name="dt/other.md")))
    found = build_reader(draft, card="mine", write_scope=held)
    assert quotes_of(found) == ["a message broker"]
    assert handoff(draft).is_file()
    assert "may not save one for this draft" in found["notes"][0]


THEN = "2020-01-01T00:00:00+00:00"


def said_of(draft, since=THEN, card="mine"):
    found = saved_since(draft, card, since)
    return found and tuple(found)


def test_what_a_reading_saved_is_read_from_the_filed_report(draft):
    assert said_of(draft) is None
    read_as(draft, [wording(), correction()])
    assert said_of(draft) == ("Saved: 1 wording, 1 correction.", 2)
    assert said_of(draft, card="other") is None
    assert said_of(draft, since=utc_instant()) is None
    read_as(draft, [wording()], as_read="0" * 12)
    assert said_of(draft) == ("Saved: 1 wording, 0 corrections. The draft changed since.", 1)


def test_a_reading_filed_in_the_second_the_last_one_was_is_told_from_it(draft):
    read_as(draft, [wording()])
    since = utc_instant()
    assert said_of(draft, since) is None
    read_as(draft, [wording()])
    assert said_of(draft, since) is not None


@pytest.mark.parametrize(
    ("earlier", "says"),
    [
        ([], "Saved: no findings."),
        ([wording()], "Saved: no findings. It replaces 1 earlier one."),
        ([wording(), correction()], "Saved: no findings. It replaces 2 earlier ones."),
    ],
)
def test_an_empty_reading_says_how_many_open_findings_it_replaced(draft, earlier, says):
    read_as(draft, earlier)
    found = read_as(draft, [])
    assert found["replaced"] == len(earlier)
    assert said_of(draft) == (says, 0)
    assert shown(draft)["replaced"] is None


def test_what_was_settled_gone_or_another_cards_is_not_counted_as_replaced(draft):
    made_card("other")
    kept = read_as(draft, [wording(), correction(), wording("It is cheap.", term=None)])
    read_as(draft, [wording()], card="other")
    dismiss(draft, kept["findings"][1]["id"])
    draft.write_text(DRAFT.replace("It is cheap.", "It is dear."), encoding="utf-8")
    assert read_as(draft, [])["replaced"] == 1


def test_an_empty_section_counts_only_what_it_read(draft):
    read_as(draft, [wording(), wording("It is cheap.", term=None)])
    assert read_as(draft, [], section="Money")["replaced"] == 1
    assert said_of(draft)[0] == "Saved: no findings. It replaces 1 earlier one."
    assert read_as(draft, [wording()])["replaced"] is None


def test_a_report_whose_filing_was_cut_short_is_not_vouched_for(draft):
    read_as(draft, [wording()])
    later = report_json(draft).stat().st_mtime + 5
    os.utime(report_json(draft), (later, later))
    with pytest.raises(Conflict, match="cut short"):
        saved_since(draft, "mine", utc_instant())
    assert said_of(draft, since="2999-01-01T00:00:00+00:00") is None


@pytest.mark.parametrize(
    ("text", "sure", "goes"),
    [
        ('{"card": "mine"}', False, True),
        ('{"card": " mine "}', False, True),
        ('{"card": "ece"}', True, False),
        ('{"findings": []}', False, False),
        ('{"findings": []}', True, True),
        ("{", False, False),
        ("{", True, True),
        ("[]", True, True),
        ('{"card": 3}', True, True),
    ],
)
def test_a_hand_over_is_discarded_only_when_it_is_that_readings(draft, text, sure, goes):
    handoff(draft).write_text(text, encoding="utf-8")
    discard(draft, READER_JSON, THEN, "mine", sure)
    assert handoff(draft).exists() is not goes
    handoff(draft).write_text(text, encoding="utf-8")
    os.utime(handoff(draft), (1, 1))
    discard(draft, READER_JSON, THEN, "mine", sure)
    assert handoff(draft).is_file()


def mark_of(draft):
    printed = build_reader_brief(draft, card="mine")["text"]
    return re.search(r"^Text as read: ([0-9a-f]{12})$", printed, re.M).group(1)


def test_a_draft_edited_while_it_was_read_makes_the_new_report_stale(draft):
    mark = mark_of(draft)
    assert read_as(draft, [wording()], as_read=mark)["states"][0]["stale"] is False
    draft.write_text(DRAFT + "More.\n", encoding="utf-8")
    (state,) = read_as(draft, [wording()], as_read=mark)["states"]
    assert (state["stale"], state["why"]) == (True, "draft")
    (state,) = read_as(draft, [wording()], as_read=mark_of(draft))["states"]
    assert state["stale"] is False


@pytest.mark.parametrize("said", [None, 3, "", "the text", "3F" * 6])
def test_a_mark_that_is_not_one_is_passed_over(draft, said):
    (state,) = read_as(draft, [wording()], as_read=said)["states"]
    assert state["stale"] is False


def test_a_finding_whose_sentence_changed_while_it_was_read_is_left_out(draft):
    mark = mark_of(draft)
    draft.write_text(DRAFT.replace("a message broker", "a relay"), encoding="utf-8")
    found = read_as(draft, [wording(), correction()], as_read=mark)
    assert quotes_of(found) == ["926 bit/s"]
    assert len(found["dropped"]) == 1 and found["states"][0]["why"] == "draft"


def test_known_settles_the_whole_term_only(draft):
    one = read_as(draft, [wording("state machine", term="state machine")])["findings"][0]["id"]
    build_card_knows("mine", ["state"])
    assert shown(draft)["settled"] == {}
    build_card_knows("mine", ["State  Machine"])
    assert shown(draft)["settled"] == {one: "known"}
    assert shown(draft)["states"][0]["stale"] is False


def test_a_term_the_reader_knows_settles_no_correction(draft):
    read_as(draft, [correction(term="broker"), wording(term=None)])
    build_card_knows("mine", ["broker"])
    assert shown(draft)["settled"] == {}


BOOK_SPEC = """# Composable Twins

- solutions: none

## Part I {#part-i}

### What a twin is {#ch-one}

Chapter one.

### What a twin costs {#ch-two}

Chapter two.
"""
ONE = "# One\n\nAn event log keeps each change in order.\n"


@pytest.fixture
def chapter(book):
    first = book / "ch-one.md"
    first.write_text(ONE, encoding="utf-8")
    write_unit_glossary(first, "- **REST API** -- an interface over HTTP")
    return made_draft(name=f"{book.name}/ch-two.md")


def redefined(chapter):
    write_unit_glossary(chapter.with_name("ch-one.md"), "- **REST API** -- something else")


CHANGES = {
    "draft": lambda chapter: chapter.write_text(DRAFT + "\nMore.\n", encoding="utf-8"),
    "card": lambda _: made_card(text=CARD.replace("An engineer.", "A chemist.")),
    "earlier chapters": redefined,
    "card gone": lambda _: build_card_delete("mine"),
    "card unreadable": lambda _: made_card(text="# Mine\n"),
}


@pytest.mark.parametrize("change", CHANGES)
def test_each_change_makes_the_part_stale_and_says_why(chapter, change):
    state = read_as(chapter, [wording()])["states"]
    read = state[0]["read"]
    assert read is not None
    assert state == [{"card": "mine", "stale": False, "why": None, "read": read, "latest": read}]
    CHANGES[change](chapter)
    (state,) = shown(chapter)["states"]
    assert (state["stale"], state["why"]) == (True, change)


def test_a_part_read_alone_takes_nothing_from_the_earlier_chapters(chapter):
    found = read_as(chapter, [], alone=True)
    assert (found["parts"][0]["alone"], found["parts"][0]["taught"]) == (True, {})
    redefined(chapter)
    assert shown(chapter)["states"][0]["stale"] is False
    chapter.parent.joinpath("ch-one.md").unlink()
    assert build_reader(chapter)["notes"] == []


def test_a_chapter_without_a_glossary_is_named(chapter):
    chapter.with_name("ch-one.md").write_text(ONE, encoding="utf-8")
    dossier_dir(chapter.with_name("ch-one.md")).joinpath("scope.md").unlink(missing_ok=True)
    found = read_as(chapter, [])
    assert found["notes"] == ["No glossary to take terms from: What a twin is."]


def test_reading_one_section_again_leaves_the_others_stale(draft):
    read_as(draft, [], section="Cost")
    read_as(draft, [], section="Other")
    draft.write_text(DRAFT + "\nMore.\n", encoding="utf-8")
    assert read_as(draft, [], section="Cost")["states"][0]["why"] == "draft"
    assert read_as(draft, [], section="Other")["states"][0]["why"] is None


def test_a_deleted_card_leaves_a_report_that_says_so(draft):
    found = read_as(draft, [wording()])
    build_card_knows("mine", ["broker"])
    assert shown(draft)["settled"] != {}
    build_card_delete("mine")
    after = shown(draft)
    assert after["states"][0]["why"] == "card gone"
    assert after["settled"] == {}
    assert after["findings"] == found["findings"]


def _latin(path):
    path.write_bytes(CARD.replace("calculus", "calc\u00fcl").encode("latin-1"))


def _link(path):
    path.rename(path.with_name("real.txt"))
    try:
        path.symlink_to(path.with_name("real.txt"))
    except OSError:
        pytest.skip("no symlinks here")


def _folder(path):
    path.unlink()
    path.mkdir()


@pytest.mark.parametrize("spoil", [_latin, _link, _folder])
def test_a_card_that_cannot_be_read_leaves_a_report_that_says_so(draft, spoil):
    read_as(draft, [wording()])
    build_card_knows("mine", ["broker"])
    spoil(config.READER_CARDS_DIR / "mine.md")
    after = shown(draft)
    assert (after["states"][0]["why"], after["settled"]) == ("card unreadable", {})
    assert quotes_of(after) == ["a message broker"]


def test_a_finding_whose_place_is_gone_is_listed_gone(draft):
    found = read_as(draft, [wording(), correction()])
    one, other = (f["id"] for f in found["findings"])
    dismiss(draft, one)
    draft.write_text(DRAFT.replace("should not", "must not"), encoding="utf-8")
    after = shown(draft)
    assert (after["gone"], after["settled"]) == ([one], {})
    assert other not in after["gone"]


def test_a_sentence_that_grew_is_another_place(draft):
    read_as(draft, [wording("It is cheap", term=None)])
    draft.write_text(DRAFT.replace("It is cheap.", "Now, It is cheap."), encoding="utf-8")
    assert len(shown(draft)["gone"]) == 1


def test_a_finding_follows_its_sentence(draft):
    one = read_as(draft, [wording("sensor.read", term=None)])["findings"][0]
    draft.write_text(DRAFT.replace("## Cost", "New.\n\n## Cost"), encoding="utf-8")
    (after,) = shown(draft)["findings"]
    assert (after["line"], after["span"]["from_line"]) == (one["line"] + 2, one["line"] + 2)
    assert after["id"] == one["id"]


def test_a_finding_naming_a_paper_that_left_the_ledger_is_hidden_until_it_returns(
    draft, ledger_con
):
    made_card("other")
    said = [wording(fix=f"as [@{KEY}] says"), wording("cheap", term=None, why=f"see [@{KEY}]")]
    found = read_as(draft, [*said, correction()])
    dismiss(draft, found["findings"][0]["id"])
    held = [row[0] for row in ledger_con.execute("SELECT status FROM items")]
    ledger_con.execute("UPDATE items SET status = 'no_pdf'")
    ledger_con.commit()
    after = read_as(draft, [], card="other")
    for each in (after, shown(draft)):
        assert (quotes_of(each), each["gone"], each["settled"]) == (["926 bit/s"], [], {})
        assert "2 findings are not shown: each names a paper" in each["notes"][0]
    assert KEY not in review.report_path(draft, "reader").read_text(encoding="utf-8")
    ledger_con.execute("UPDATE items SET status = ?", held)
    ledger_con.commit()
    back = shown(draft)
    assert [f["id"] for f in back["findings"]] == [f["id"] for f in found["findings"]]
    assert back["settled"] == {found["findings"][0]["id"]: "dismissed"}


def during(monkeypatch, act):
    """Runs `act` once, inside the render, when the record's lock must be free."""
    real, waiting = review.write, [act]

    def write(*args, **kwargs):
        if waiting:
            waiting.pop()()
        return real(*args, **kwargs)

    monkeypatch.setattr(review, "write", write)
    monkeypatch.setattr(_accept, "WAIT_SECONDS", 0)


def decide(draft, *ids):
    with _accept.locked(draft):
        dismiss(draft, *ids)


def agree(draft, found):
    accepted = _accept.accepted_ids(_accept.load(draft))
    assert found["settled"] == shown(draft)["settled"] == dict.fromkeys(accepted, "dismissed")
    text = review.report_path(draft, "reader").read_text(encoding="utf-8")
    assert text.count(": dismissed") == len(accepted)


def test_a_dismissal_made_while_a_read_is_filed_keeps_its_finding(draft, monkeypatch):
    one = read_as(draft, [wording()])["findings"][0]["id"]
    during(monkeypatch, lambda: decide(draft, one))
    found = read_as(draft, [])
    assert found["settled"] == {one: "dismissed"}
    agree(draft, found)


def test_a_dismissal_made_while_a_move_is_filed_goes_to_the_copy(draft, monkeypatch):
    one = read_as(draft, [wording()])["findings"][0]["id"]
    build_card_copy("mine", "copy")
    during(monkeypatch, lambda: decide(draft, one))
    found = build_reader(draft, card="mine", move_to="copy", formats=("md",))
    assert list(found["settled"]) == [found["findings"][0]["id"]] != [one]
    agree(draft, found)


def test_an_undo_made_while_a_move_is_filed_opens_the_copys_finding(draft, monkeypatch):
    dismiss(draft, read_as(draft, [wording()])["findings"][0]["id"])
    build_card_copy("mine", "copy")
    during(monkeypatch, lambda: decide(draft))
    found = build_reader(draft, card="mine", move_to="copy", formats=("md",))
    assert (found["settled"], len(found["findings"])) == ({}, 1)
    agree(draft, found)


def test_a_note_of_a_render_started_again_is_filed_once(draft, monkeypatch, ledger_con):
    one = read_as(draft, [wording(why=f"see [@{KEY}]")])["findings"][0]["id"]
    ledger_con.execute("UPDATE items SET status = 'no_pdf'")
    ledger_con.commit()
    during(monkeypatch, lambda: decide(draft, one))
    made_card("other")
    assert len(read_as(draft, [], card="other")["notes"]) == len(filed(draft)["notes"]) == 1


def test_a_move_with_a_record_nobody_can_read_changes_nothing(draft):
    dismiss(draft, read_as(draft, [wording()])["findings"][0]["id"])
    build_card_copy("mine", "copy")
    _accept.accepted_path(draft).write_text("{", encoding="utf-8")
    folder = report_json(draft).parent
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    with pytest.raises(_accept.RecordUnreadable):
        build_reader(draft, card="mine", move_to="copy")
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before


def test_a_dismissed_finding_survives_a_read_that_misses_it(draft):
    one, two = (f["id"] for f in read_as(draft, [wording(), correction()])["findings"])
    dismiss(draft, one)
    found = read_as(draft, [])
    assert [f["id"] for f in found["findings"]] == [one]
    assert found["settled"] == {one: "dismissed"} and two not in found["settled"]
    draft.write_text(DRAFT.replace("should not", "must not"), encoding="utf-8")
    assert read_as(draft, [])["findings"] == []


def test_an_acceptance_record_nobody_can_read_dismisses_nothing_and_says_so(draft):
    dismiss(draft, read_as(draft, [wording()])["findings"][0]["id"])
    _accept.accepted_path(draft).write_text("{", encoding="utf-8")
    after = shown(draft)
    assert after["settled"] == {}
    assert "No finding shows as dismissed" in after["notes"][0]


def test_moving_gives_the_findings_and_dismissals_to_the_copy(draft):
    made_card("other")
    kept = read_as(draft, [wording("cold-path", term=None)], card="other")["findings"][0]
    found = read_as(draft, [wording(), correction()])
    before = [f for f in found["findings"] if f["card"] == "mine"]
    dismiss(draft, before[0]["id"], kept["id"])
    build_card_copy("mine", "copy")
    found = build_reader(draft, card="mine", move_to="copy", formats=("md",))
    moved = [f for f in found["findings"] if f["card"] == "copy"]
    assert [p["card"] for p in found["parts"]] == ["other", "copy"]
    assert [f["quote"] for f in moved] == ["a message broker", "926 bit/s"]
    assert moved[0]["id"] != before[0]["id"] and moved[1]["id"] == before[1]["id"]
    assert found["settled"] == {kept["id"]: "dismissed", moved[0]["id"]: "dismissed"}
    assert _accept.accepted_ids(_accept.load(draft)) == {kept["id"], moved[0]["id"]}
    assert [s["why"] for s in found["states"]] == [None, None]
    assert found["states"][1]["read"] is not None
    assert "--card mine --move-to copy" in filed(draft)["command"]
    build_card_knows("copy", ["broker"])
    assert shown(draft)["states"][1]["stale"] is False
    # The copy's own read hashes to the ids the move gave.
    assert read_as(draft, [wording()], card="copy")["findings"][-1]["id"] == moved[0]["id"]


def test_a_move_that_cannot_file_loses_no_dismissal(draft, monkeypatch):
    one = read_as(draft, [wording()])["findings"][0]["id"]
    dismiss(draft, one)
    build_card_copy("mine", "copy")

    def fails(*_):
        raise Conflict("no")

    monkeypatch.setattr(review, "write_json", fails)
    with pytest.raises(Conflict):
        build_reader(draft, card="mine", move_to="copy")
    assert shown(draft)["settled"] == {one: "dismissed"}


def test_a_move_is_refused_where_it_would_mix_two_reads(draft):
    made_card("other")
    read_as(draft, [wording()])
    before = report_json(draft).read_bytes()
    for card, to, refusal in (
        (None, "other", UsageRefused),
        ("mine", "ece", UsageRefused),
        ("mine", "nobody", NotFound),
        ("other", "other", NotFound),
        ("mine", "mine", Conflict),
    ):
        with pytest.raises(refusal):
            build_reader(draft, card=card, move_to=to)
    assert report_json(draft).read_bytes() == before


def test_a_move_with_no_report_is_not_found(draft):
    with pytest.raises(NotFound):
        build_reader(draft, card="ece", move_to="mine")


def test_two_writers_keep_both_parts(draft, monkeypatch):
    made_card("other")
    hand_over(draft, [wording()])
    real, inside, errors = review.write, threading.Event(), []

    def slow(*args, **kwargs):
        if threading.current_thread() is first:
            hand_over(draft, [correction()])
            inside.set()
            second.join(0.3)
            assert second.is_alive()
        return real(*args, **kwargs)

    def run(card):
        try:
            build_reader(draft, card=card, formats=("md",))
        except BaseException as exc:
            errors.append(exc)

    monkeypatch.setattr(review, "write", slow)
    first = threading.Thread(target=run, args=("mine",))
    second = threading.Thread(target=lambda: (inside.wait(10), run("other")))
    first.start()
    second.start()
    first.join(30)
    second.join(30)
    assert errors == []
    after = shown(draft)
    assert {p["card"] for p in after["parts"]} == {"mine", "other"}
    assert (quotes_of(after, "mine"), quotes_of(after, "other")) == (
        ["a message broker"],
        ["926 bit/s"],
    )


def test_a_report_held_too_long_is_busy_and_costs_the_agent_nothing(draft, monkeypatch):
    monkeypatch.setattr(reader, "WAIT_SECONDS", 0)
    hand_over(draft, [wording()])
    lock = review.report_dir(draft) / "survey.reader.lock"
    with _file_lock.held(lock), pytest.raises(WriterBusy):
        build_reader(draft, card="mine")
    assert handoff(draft).is_file()


def test_a_hand_over_another_run_took_first_prints_the_report(draft, monkeypatch):
    read_as(draft, [wording()])
    hand_over(draft, [correction()])
    real = _file_lock.waited

    def taken_first(path, seconds):
        handoff(draft).unlink()
        return real(path, seconds)

    monkeypatch.setattr(_file_lock, "waited", taken_first)
    assert quotes_of(build_reader(draft, card="mine")) == ["a message broker"]


def test_the_report_holds_no_date_and_the_run_file_does(draft, monkeypatch):
    times = iter(["2026-12-01T10:00:00+00:00", "2026-12-02T10:00:00+00:00"])
    monkeypatch.setattr(reader, "utc_instant", lambda: next(times))
    read_as(draft, [], section="Cost")
    found = read_as(draft, [wording(SOLD)], section="Other")
    assert found["states"][0]["read"] == "2026-12-01T10:00:00+00:00"
    assert _reader_run.last(draft) == {
        ("mine", "Cost", 1): "2026-12-01T10:00:00+00:00",
        ("mine", "Other", 1): "2026-12-02T10:00:00+00:00",
    }
    for suffix in ("json", "md"):
        text = review.report_path(draft, "reader", suffix).read_text(encoding="utf-8")
        assert "2026-12" not in text
    run = report_json(draft).with_name("survey.reader.run.json")
    run.write_text('{"read": [1, {"card": 1}, {"card": "mine", "section": 2}]}', encoding="utf-8")
    assert shown(draft)["states"][0]["read"] is None
    run.write_text("{}", encoding="utf-8")
    assert shown(draft)["states"][0]["read"] is None


def test_the_brief_holds_the_card_and_what_was_taught(chapter):
    found = build_reader_brief(chapter, card="mine")
    assert found["text"].startswith(CARD.rstrip())
    assert "- REST API (What a twin is): an interface over HTTP" in found["text"]
    assert str(chapter.with_name("ch-one.md")) in found["text"]
    assert [row["term"] for row in found["taught"]["terms"]] == ["REST API"]
    assert "--card mine --brief" in found["command"]
    assert_matches_schema(json.loads(json.dumps(found)))
    alone = build_reader_brief(chapter, card="mine", alone=True)
    assert alone["taught"] == {**found["taught"], "terms": [], "drafts": [], "book": None}
    assert "REST API" not in alone["text"] and "by itself" in alone["text"]
    assert not report_json(chapter).exists()


def test_the_brief_says_what_it_could_not_take_from(chapter):
    first = chapter.with_name("ch-one.md")
    first.write_text(ONE, encoding="utf-8")
    dossier_dir(first).joinpath("scope.md").unlink(missing_ok=True)
    found = build_reader_brief(chapter, card="mine")
    assert "No glossary to take terms from: What a twin is." in found["text"]
    assert "\nNothing.\n" in found["text"]


def test_an_outline_nobody_can_read_teaches_nothing_and_says_so(chapter):
    outline = config.DRAFTS_DIR / "twins"
    from chitragupta.core.draft.spec import spec_path

    read_as(chapter, [], glossary=[LINE])
    spec_path(outline).write_bytes(b"\xff")
    found = build_reader_brief(chapter, card="mine")
    assert found["taught"]["book"] is None
    assert found["notes"] == found["taught"]["notes"] != []
    assert found["notes"][0] in found["text"]
    assert found["notes"][0] in shown(chapter)["notes"]
    after = read_as(chapter, [])
    assert after["glossary"] == [] and len(filed(chapter)["glossary"]) == 1


def test_a_brief_needs_a_card_that_can_be_used(draft):
    made_card("broken", "# Broken\n")
    for card, refusal in ((None, UsageRefused), ("broken", UsageRefused), ("nobody", NotFound)):
        with pytest.raises(refusal):
            build_reader_brief(draft, card=card)


LINE = {
    "term": "event log",
    "unit": "ch-one",
    "sentence": "An event log keeps each change in order.",
    "definition": "a record of each change, in order",
}


def test_a_glossary_line_goes_once_the_glossary_has_the_term(chapter):
    made_card("other")
    found = read_as(chapter, [], glossary=[LINE, {**LINE, "unit": "ch-nine"}])
    assert [(g["term"], g["title"]) for g in found["glossary"]] == [("event log", "What a twin is")]
    assert "Glossary line 2 of those given was left out" in found["dropped"][0]
    # Asked for once, however often it is handed over.
    again = read_as(chapter, [], card="other", glossary=[{**LINE, "definition": "a history"}])
    assert [g["definition"] for g in again["glossary"]] == ["a history"]
    assert "event log" in review.report_path(chapter, "reader").read_text(encoding="utf-8")
    write_unit_glossary(chapter.with_name("ch-one.md"), "- **event log** -- a history")
    assert shown(chapter)["glossary"] == []


def test_a_glossary_line_needs_the_chapters_the_reader_read(chapter):
    found = read_as(chapter, [], alone=True, glossary=[LINE] * 51)
    assert found["glossary"] == []
    assert found["dropped"][-1] == "1 more glossary line left out: a read takes its first 50."


def test_a_report_nobody_can_read_is_not_replaced(draft):
    read_as(draft, [wording()])
    report_json(draft).write_text("{", encoding="utf-8")
    hand_over(draft, [correction()])
    for card in (None, "mine"):
        with pytest.raises(UsageRefused, match="cannot be read"):
            build_reader(draft, card=card)
    assert report_json(draft).read_text(encoding="utf-8") == "{"
    assert handoff(draft).is_file()


def test_the_report_of_the_stems_other_file_is_not_this_drafts(draft):
    read_as(draft, [wording()])
    other = made_draft("\\section{A}\n\nWords here.\n", "dt/survey.tex")
    with pytest.raises(NotFound):
        build_reader(other)
    hand_over(other, [wording("Words")])
    with pytest.raises(Conflict):
        build_reader(other, card="mine")
    assert handoff(other).is_file()


def test_neither_a_hand_over_nor_a_lock_is_in_a_snapshot_or_a_backup(draft):
    read_as(draft, [wording()])
    hand_over(draft, [wording()])
    (dossier_dir(draft) / "scope.md").write_text("- aim: x\n", encoding="utf-8")
    snap = _versions.take(draft, trigger="manual", label="one", with_dossier=True)
    copies = [path.name for path in snap.path.rglob("*")]
    names = [name for _, name in bundle_members([], True)]
    assert "scope.md" in copies and "reader.json" not in copies
    assert not any(name.endswith(("/reader.json", ".lock")) for name in names)
    assert "review/dt/survey.reader.json" in names
