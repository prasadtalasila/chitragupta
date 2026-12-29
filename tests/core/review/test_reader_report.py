import json
from typing import get_args

import pytest

from chitragupta.core.profile.cards import build_card_knows
from chitragupta.core.review import _reader_report
from chitragupta.core.review._reader_render import STALE, render_markdown
from chitragupta.core.review._reader_report import held, open_findings
from chitragupta.core.review.agenda import _accept
from tests.core.review.reader_kit import (
    draft,
    DRAFT,
    KEY,
    correction,
    read_as,
    report_json,
    shown,
    wording,
)


def raw(draft):
    return json.loads(report_json(draft).read_text(encoding="utf-8"))


def test_open_findings_are_neither_gone_nor_known_and_a_dismissed_one_is_left_to_the_agenda(draft):
    said = [wording(), wording("cheap", term=None), correction(), wording("state machine", "FSM")]
    found = read_as(draft, said)["findings"]
    build_card_knows("mine", ["broker"])
    _accept.write(draft, [{"id": found[2]["id"]}], "command")
    draft.write_text("# New\n\n" + DRAFT.replace("cheap", "dear"), encoding="utf-8")
    (one, two) = open_findings(draft, raw(draft), {KEY})
    assert ([one["id"], two["id"]]) == [found[2]["id"], found[3]["id"]]
    assert one["line"] == found[2]["line"] + 2


def test_open_findings_name_no_paper_the_ledger_lacks(draft):
    read_as(draft, [wording(fix=f"as [@{KEY}] says"), correction()])
    assert [f["kind"] for f in open_findings(draft, raw(draft), set())] == ["correction"]


@pytest.mark.parametrize("damage", [None, 3, [3], [{"id": 1}], {}])
def test_a_damaged_row_is_left_out(draft, damage):
    read_as(draft, [wording()])
    whole = raw(draft)
    assert held({**whole, "findings": damage}).findings == []
    assert held({**whole, "parts": damage}).parts == []
    assert held({**whole, "glossary": damage}).glossary == []
    part = whole["parts"][0]
    for basis in ({}, {**part["basis"], "free": [[]]}):
        assert held({**whole, "parts": [{**part, "basis": basis}]}).parts == []
    assert held({**whole, "findings": [{**whole["findings"][0], "kind": "odd"}]}).findings == []


def test_of_two_places_that_read_the_same_the_nearest_is_shown(draft):
    read_as(draft, [wording("A second one", term=None)])
    draft.write_text(DRAFT.replace("## Cost", "A second one here.\n\n## Cost"), encoding="utf-8")
    (after,) = shown(draft)["findings"]
    assert after["line"] == DRAFT[: DRAFT.index("A sentence")].count("\n") + 3


def test_the_markdown_groups_a_card_and_marks_what_is_settled(draft):
    said = [
        wording(),
        correction(),
        wording("cheap", term=None, rule=None),
        wording("machine", "FSM"),
    ]
    found = read_as(draft, said)
    text = render_markdown(found, found)
    assert "Read: the whole draft. 3 wording, 1 correction." in text
    assert text.index("### Corrections") < text.index("### Wording")
    assert "The card: Explain at first use." in text and "Instead: 920 bit/s" in text
    build_card_knows("mine", ["broker"])
    _accept.write(draft, [{"id": found["findings"][1]["id"]}], "command")
    after = DRAFT.replace("cheap", "dear")
    draft.write_text(after, encoding="utf-8")
    after = shown(draft)
    text = render_markdown(after, after)
    assert "1 wording, 0 corrections, 2 settled" in text
    assert "broker): the reader knows the term" in text and "): dismissed" in text
    assert "### Corrections" not in text and "cheap" not in text
    assert "Stale: the draft changed since." in text


def test_a_part_read_of_one_section_and_alone_says_so(draft):
    found = read_as(draft, [], section="Cost", alone=True)
    assert "Read: the section Cost, read alone. 0 wording, 0 corrections." in render_markdown(
        found, found
    )


def test_every_reason_a_part_is_stale_has_words():
    assert set(STALE) == set(get_args(_reader_report.Why))
