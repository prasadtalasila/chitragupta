import json
import re

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.spec._edit import build_spec_write
from chitragupta.core.profile.cards import DRAFT_READER
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review._report_files import report_files
from chitragupta.core.review.agenda import _accept, build_agenda
from chitragupta.core.review.reader import build_reader, build_reader_brief
from chitragupta.core.review.results_view import build_results
from tests.core.review.reader_kit import (
    draft,
    correction,
    described,
    filed_ids,
    made_card,
    made_draft,
    marks,
    read_as,
    report_json,
    shown,
    uses_freely,
    why_settled,
    wording,
)
from tests.kits.book import write_unit_glossary

BOOK_SPEC = """# Composable Twins

- solutions: none

## Part I {#part-i}

### What a twin is {#ch-one}

Chapter one.

### What a twin costs {#ch-two}

Chapter two.
"""
PLACE = "A cold-path report should not be reading a message broker [@sample_dt_sync_2023]."


@pytest.fixture
def chapters(book, draft):
    made = [made_draft(name=f"{book.name}/{name}.md") for name in ("ch-one", "ch-two")]
    for path in made:
        described(path)
    return made


def scope_text(path):
    held = (dossier.dossier_dir(path) / "scope.md").read_bytes().decode("utf-8")
    return held.replace("\r\n", "\n")


def swapped(book):
    one, two = "### What a twin is {#ch-one}", "### What a twin costs {#ch-two}"
    text = BOOK_SPEC.replace(one, "@").replace(two, one).replace("@", two)
    build_spec_write(str(book), text=text)


def on_agenda(path):
    items = build_agenda(path, formats=("md",))["items"]
    return [item["id"] for item in items if item["class"].startswith("reader-")]


def said_in_checks(path):
    return next(c["said"] for c in build_results(path)["checks"] if c["aid"] == "reader")


def test_a_press_keeps_the_term_with_the_draft_and_changes_no_card(draft):
    described(draft)
    before, card = scope_text(draft), (config.READER_CARDS_DIR / "mine.md").read_bytes()
    one = read_as(draft, [wording(), correction()])["findings"][0]["id"]
    after = marks(draft, knows=one)
    assert after["settled"] == {one: {"how": "known", "by": "draft", "title": None, "draft": None}}
    assert after["marked"] == {"card": "mine", "term": "broker", "knows": True, "changed": True}
    assert (after["states"][0]["stale"], after["view"]) == (False, "marked")
    assert scope_text(draft) == before.replace(
        "\n## Covers", f"\n### mine\n\n- broker\n  > {PLACE}\n\n## Covers"
    )
    assert (config.READER_CARDS_DIR / "mine.md").read_bytes() == card
    assert marks(draft, knows=one)["marked"]["changed"] is False
    assert one not in on_agenda(draft) and "1 settled" in said_in_checks(draft)
    back = marks(draft, forgets=one)
    assert (back["settled"], scope_text(draft)) == ({}, before)
    assert one in on_agenda(draft)


def test_a_sample_is_marked_as_any_other_card(draft):
    described(draft)
    one = read_as(draft, [wording()], card="ece")["findings"][0]["id"]
    assert why_settled(marks(draft, card="ece", knows=one)) == {one: "draft"}
    assert "### ece\n" in scope_text(draft)


def test_what_one_card_knows_settles_no_other_cards_finding(draft):
    described(draft)
    made_card("other")
    one = read_as(draft, [wording()])["findings"][0]["id"]
    two = read_as(draft, [wording()], card="other")["findings"][1]["id"]
    assert why_settled(marks(draft, knows=one)) == {one: "draft"} and two != one


def test_a_word_is_known_from_the_chapter_where_it_was_marked_onwards(chapters, book):
    one, two = chapters
    (first,) = filed_ids(read_as(one, [wording()]))
    (second,) = filed_ids(read_as(two, [wording()]))
    marks(one, knows=first)
    since = {
        "how": "known",
        "by": "chapter",
        "title": "What a twin is",
        "draft": "content/drafts/twins/ch-one.md",
    }
    assert shown(two)["settled"] == {second: since}
    assert on_agenda(two) == [] and "1 settled" in said_in_checks(two)
    swapped(book)
    assert shown(two)["settled"] == {} and on_agenda(two) == [second]
    assert why_settled(shown(one)) == {first: "draft"}
    build_spec_write(str(book), text=BOOK_SPEC)
    assert why_settled(shown(two)) == {second: "chapter"}
    with pytest.raises(NotFound, match="taken off there"):
        marks(two, forgets="broker")
    marks(one, forgets="Broker")
    assert shown(two)["settled"] == shown(one)["settled"] == {}


def test_a_draft_added_to_an_outline_brings_its_list(book, draft):
    loose = made_draft(name="twins/ch-zero.md")
    described(loose)
    (first,) = filed_ids(read_as(loose, [wording()]))
    marks(loose, knows=first)
    two = made_draft(name="twins/ch-two.md")
    described(two)
    (second,) = filed_ids(read_as(two, [wording()]))
    assert shown(two)["settled"] == {}
    new = "### Before {#ch-zero}\n\nZero.\n\n### What a twin is"
    build_spec_write(str(book), text=BOOK_SPEC.replace("### What a twin is", new))
    assert shown(two)["settled"][second]["title"] == "Before"


def test_a_part_read_alone_knows_its_own_list_only(chapters):
    one, two = chapters
    marks(one, knows=filed_ids(read_as(one, [wording()]))[0])
    (second,) = filed_ids(read_as(two, [wording()], alone=True))
    assert shown(two)["settled"] == {}
    assert why_settled(marks(two, knows=second)) == {second: "draft"}


def test_another_sense_is_settled_only_by_its_own_sentence(chapters):
    one, two = chapters
    marks(one, knows=filed_ids(read_as(one, [wording()]))[0])
    usual, other = wording(), wording("The state machine waits.", sense="other")
    first, second = filed_ids(read_as(two, [usual, other]))
    assert why_settled(shown(two)) == {first: "chapter"}
    marks(two, knows=first)
    assert why_settled(shown(two)) == {first: "draft"}
    held = scope_text(two)
    assert why_settled(marks(two, knows=second)) == {first: "draft", second: "draft"}
    said = "- broker (in another sense)\n  > The state machine waits.\n"
    assert f"- broker\n  > {PLACE}\n{said}" in scope_text(two)
    assert why_settled(marks(two, forgets=first)) == {first: "chapter", second: "draft"}
    marks(two, knows=first)
    assert why_settled(marks(two, forgets=second)) == {first: "draft"}
    assert scope_text(two) == held


def test_a_word_marked_only_in_another_sense_is_not_known_in_its_usual_one(chapters):
    one, two = chapters
    other = wording("The state machine waits.", sense="other")
    usual, marked = filed_ids(read_as(one, [wording(), other]))
    assert why_settled(marks(one, knows=marked)) == {marked: "draft"}
    (later,) = filed_ids(read_as(two, [wording()]))
    assert shown(two)["settled"] == {}
    brief = build_reader_brief(two, card="mine")["text"]
    assert "- broker (What a twin is, in another sense)\n  > The state machine waits.\n" in brief
    with pytest.raises(NotFound, match="not among the words"):
        marks(one, forgets="broker")
    marks(one, knows=usual)
    assert why_settled(shown(two)) == {later: "chapter"}
    marks(one, forgets="broker")
    assert why_settled(shown(one)) == {marked: "draft"}
    assert marks(one, forgets="broker (in another sense)")["settled"] == {}


def test_use_freely_on_the_card_settles_no_other_sense(draft):
    other = wording("The state machine waits.", sense="other")
    usual, second = filed_ids(read_as(draft, [wording(), other]))
    uses_freely("broker")
    assert why_settled(shown(draft)) == {usual: "card"}
    assert on_agenda(draft) == [second]


@pytest.mark.parametrize("sense", [{}, {"sense": "other"}])
def test_a_known_finding_a_later_reading_misses_stays_settled(draft, sense):
    described(draft)
    (one,) = filed_ids(read_as(draft, [wording(**sense)]))
    marks(draft, knows=one)
    after = read_as(draft, [])
    assert (filed_ids(after), why_settled(after), after["replaced"]) == ([one], {one: "draft"}, 0)
    after = read_as(draft, [], section="Cost")
    assert why_settled(after) == {one: "draft"} and after["findings"][0]["section"] == "Cost"
    assert marks(draft, forgets=one)["settled"] == {}
    assert on_agenda(draft) == [one]


def test_one_known_since_an_earlier_chapter_stays_too_but_not_when_read_alone(chapters):
    one, two = chapters
    marks(one, knows=filed_ids(read_as(one, [wording()]))[0])
    (second,) = filed_ids(read_as(two, [wording()]))
    assert why_settled(read_as(two, [])) == {second: "chapter"}
    marks(one, forgets="broker")
    assert shown(two)["settled"] == {} and filed_ids(shown(two)) == [second]
    marks(one, knows=filed_ids(shown(one))[0])
    assert read_as(two, [], alone=True)["findings"] == []
    (third,) = filed_ids(read_as(two, [wording()], alone=True))
    marks(two, knows=third)
    assert why_settled(read_as(two, [], alone=True)) == {third: "draft"}


def test_the_agenda_and_the_checks_say_that_a_word_means_something_else(draft):
    read_as(draft, [wording(sense="other")])
    listed = build_agenda(draft, formats=("md",))
    item = next(i for i in listed["items"] if i["class"] == "reader-wording")
    assert item["detail"]["sense"] == "other"
    filed = (config.REVIEW_DIR / "dt" / "survey.agenda.md").read_text(encoding="utf-8")
    assert "*read as mine; the reader knows the word in another sense*" in filed
    check = next(c for c in build_results(draft, aid="reader")["checks"] if c["aid"] == "reader")
    assert check["findings"][0]["note"] == (
        "Wording, a word known in another sense: New to this reader."
    )


def test_an_id_the_report_does_not_hold_is_said_to_be_missing(draft):
    described(draft)
    read_as(draft, [wording()])
    with pytest.raises(NotFound, match="holds no finding `0123456789ab`"):
        marks(draft, forgets="0123456789ab")


def test_the_filed_report_says_when_it_was_filed_and_where_later_answers_show(draft):
    read_as(draft, [wording()])
    text = report_json(draft).with_suffix(".md").read_text(encoding="utf-8")
    assert re.search(r"\nFiled 20\d\d-\d\d-\d\d \d\d:\d\d UTC\. An answer given since", text)
    assert "`review reader`" in text


def test_what_settles_a_finding_moves_the_mark_of_the_reports_index(chapters):
    one, two = chapters

    def mark(path):
        return next(r["answers"] for r in report_files(path) if r["kind"] == "reader")

    (first,) = filed_ids(read_as(one, [wording()]))
    read_as(two, [wording()])
    before = mark(two)
    marks(one, knows=first)
    marked = mark(two)
    assert before != marked and mark(two) == marked
    marks(one, forgets=first)
    assert mark(two) == before
    uses_freely("broker")
    assert mark(two) != before
    kinds = {r["kind"] for r in report_files(two) if r["answers"] is not None}
    assert kinds == {"reader"}


def test_a_sense_is_kept_and_leaves_the_id_as_it_was(draft):
    plain = read_as(draft, [wording()])["findings"][0]
    said = read_as(draft, [wording(sense="other")])["findings"][0]
    assert (plain["sense"], said["sense"]) == (None, "other") and said["id"] == plain["id"]
    text = json.loads(report_json(draft).read_text(encoding="utf-8"))
    assert text["findings"][0]["sense"] == "other"
    assert "`broker` in another sense" in report_json(draft).with_suffix(".md").read_text("utf-8")
    del text["findings"][0]["sense"]
    report_json(draft).write_text(json.dumps(text), encoding="utf-8")
    assert shown(draft)["findings"][0]["sense"] is None


def test_a_sense_means_something_only_for_a_wording_finding_about_a_term(draft):
    found = read_as(draft, [wording(term=None, sense="other"), correction(sense="other")])
    assert [f["sense"] for f in found["findings"]] == [None, None]
    dropped = read_as(draft, [correction(), wording(sense="same")])["dropped"]
    assert "its `sense` is unknown" in dropped[0]


def test_a_card_edited_by_a_person_still_settles_and_says_so(draft):
    described(draft)
    (one,) = filed_ids(read_as(draft, [wording()]))
    uses_freely("broker")
    assert why_settled(shown(draft)) == {one: "card"}
    marks(draft, knows=one)
    assert why_settled(shown(draft)) == {one: "draft"}
    (config.READER_CARDS_DIR / "mine.md").unlink()
    assert why_settled(shown(draft)) == {one: "draft"}


def test_a_dismissed_finding_stays_dismissed_when_its_word_is_known(draft):
    described(draft)
    (one,) = filed_ids(read_as(draft, [wording()]))
    _accept.write(draft, [{"id": one}], "command")
    assert why_settled(marks(draft, knows=one)) == {one: "dismissed"}


def test_what_names_no_word_is_refused(draft):
    described(draft)
    with pytest.raises(NotFound, match="No reader has read"):
        marks(draft, knows="aaaa")
    found = read_as(draft, [wording(term=None), correction(term="broker")])["findings"]
    for each in found:
        with pytest.raises(UsageRefused, match="about a term"):
            marks(draft, knows=each["id"])
    with pytest.raises(NotFound, match="holds no finding `aaaa`"):
        marks(draft, knows="aaaa")
    with pytest.raises(UsageRefused, match="need --card"):
        marks(draft, card=None, knows="aaaa")
    with pytest.raises(UsageRefused, match="cannot name a card"):
        marks(draft, card="../x", forgets="broker")
    with pytest.raises(NotFound, match="not among the words"):
        marks(draft, forgets="broker")


def test_a_word_written_by_hand_comes_off_with_no_report_on_file(draft):
    path = described(draft, "An engineer.\n\n### mine\n\n- broker")
    found = marks(draft, forgets="broker")
    assert (found["findings"], found["states"], found["settled"]) == ([], [], {})
    assert "### mine" not in path.read_text(encoding="utf-8")


def test_lines_and_chapters_that_cannot_be_read_are_said_and_passed_over(chapters):
    one, two = chapters
    path = described(two, "An engineer.\n\n### mine\n\nprose\n- broker")
    line = path.read_text(encoding="utf-8").split("\n").index("prose") + 1
    (dossier.dossier_dir(one) / "scope.md").write_bytes(b"\xff")
    (second,) = filed_ids(read_as(two, [wording()]))
    found = shown(two)
    assert why_settled(found) == {second: "draft"}
    said = f"What a twin costs: line {line} of its scope.md is not read as a word its reader knows."
    assert said in found["notes"]
    assert sum(note.startswith("What a twin is is passed over") for note in found["notes"]) == 1
    brief = build_reader_brief(two, card="mine")
    assert brief["text"].count("is passed over") == 1 and said in brief["text"]


def test_the_brief_gives_each_word_with_its_chapter_and_sentence(chapters):
    one, two = chapters
    write_unit_glossary(one, "- **REST API** -- an interface over HTTP")
    described(one)
    marks(one, knows=filed_ids(read_as(one, [wording()]))[0])
    described(two, "An engineer.\n\n### mine\n\n- load")
    brief = build_reader_brief(two, card="mine")
    assert (
        "\n# Known in this book\n\n"
        f"- broker (What a twin is)\n  > {PLACE}\n- load (What a twin costs)\n"
    ) in brief["text"]
    assert [word["term"] for word in brief["known"]] == ["broker", "load"]
    alone = build_reader_brief(two, card="mine", alone=True)
    assert "\n# Known in this draft\n\n- load (this draft)\n" in alone["text"]
    other = build_reader_brief(two, card="ece")
    assert "# Known in this book\n\nNothing.\n" in other["text"]


def test_a_draft_with_no_card_is_read_as_the_reader_it_describes(draft):
    described(draft, "A plant engineer.\n\n### draft-reader\n\n- load")
    brief = build_reader_brief(draft, card=DRAFT_READER)
    assert brief["text"].startswith("# This draft's reader\n\n## Reader\nA plant engineer.\n\n")
    assert "lists no terms" in brief["text"] and "- load (this draft)" in brief["text"]
    found = read_as(draft, [wording(rule="A plant engineer.")], card=DRAFT_READER)
    (one,) = filed_ids(found)
    assert found["findings"][0]["rule"] == "A plant engineer."
    assert why_settled(marks(draft, card=DRAFT_READER, knows=one)) == {one: "draft"}
    assert shown(draft)["states"][0]["why"] is None
    assert said_in_checks(draft).startswith("This draft's reader: 0 wording")
    text = report_json(draft).with_suffix(".md").read_text(encoding="utf-8")
    assert "\n## This draft's reader\n" in text
    marks(draft, card=DRAFT_READER, forgets="broker")
    listed = build_agenda(draft, formats=("md",))
    assert next(i for i in listed["items"] if i["class"] == "reader-wording")["detail"][
        "cards"
    ] == [DRAFT_READER]
    filed = (config.REVIEW_DIR / "dt" / "survey.agenda.md").read_text(encoding="utf-8")
    assert "*read as this draft's reader*" in filed


@pytest.mark.parametrize("text", ["A chemist.", "", None])
def test_a_changed_description_makes_the_reading_stale(draft, text):
    path = described(draft)
    read_as(draft, [wording()], card=DRAFT_READER)
    path.unlink() if text is None else described(draft, text)
    (state,) = shown(draft)["states"]
    assert (state["stale"], state["why"]) == (True, "reader")
    (dossier.dossier_dir(draft) / "scope.md").write_bytes(b"\xff")
    assert shown(draft)["states"][0]["why"] == "reader"


@pytest.mark.parametrize("scope", [None, "# Scope\n\n## Reader\n\n### draft-reader\n\n- load\n"])
def test_a_draft_that_describes_no_reader_is_refused_with_what_to_do(draft, scope):
    if scope:
        (dossier.dossier_dir(draft) / "scope.md").write_text(scope, encoding="utf-8")
    for build in (build_reader_brief, lambda *a, **k: read_as(draft, [wording()], **k)):
        with pytest.raises(UsageRefused, match="under `## Reader`.*or name a card"):
            build(draft, card=DRAFT_READER)


def test_a_hand_over_for_the_drafts_reader_is_not_taken_in_for_a_card(draft):
    described(draft)
    with pytest.raises(UsageRefused, match="written for the card `draft-reader`"):
        read_as(draft, [wording()], hand={"card": DRAFT_READER})
    assert build_reader(draft, card=DRAFT_READER, formats=("md",))["states"][0]["card"] == (
        DRAFT_READER
    )


def test_a_reading_says_how_many_open_findings_it_did_not_find_again(draft):
    described(draft)
    said = [wording(), correction(), wording("It is cheap.", term=None)]
    first = read_as(draft, said)
    assert (first["found"], first["replaced"]) == (3, 0)
    marks(draft, knows=first["findings"][0]["id"])
    after = read_as(draft, [correction()])
    assert (after["found"], after["replaced"]) == (1, 1)


@pytest.mark.parametrize("where", ["She runs a plant.", ""])
def test_a_press_under_the_drafts_own_heading_leaves_its_reading_current(draft, where):
    described(draft, f"An engineer.\n\n### draft-reader\n\n{where}")
    (one,) = filed_ids(read_as(draft, [wording(rule="An engineer.")], card=DRAFT_READER))
    marks(draft, card=DRAFT_READER, knows=one)
    assert shown(draft)["states"][0]["why"] is None
    marks(draft, card=DRAFT_READER, forgets=one)
    assert shown(draft)["states"][0]["why"] is None


def test_a_finding_that_marks_no_word_is_said_to_mark_none(draft):
    described(draft)
    found = read_as(draft, [wording(term=None), correction()])
    for each in found["findings"]:
        with pytest.raises(UsageRefused, match=f"`{each['id']}` marks no word"):
            marks(draft, forgets=each["id"])
