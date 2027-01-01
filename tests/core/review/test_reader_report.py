import json
import shutil
from datetime import UTC, datetime
from typing import get_args

import pytest

from chitragupta.core import config
from chitragupta.core.review import _reader_report
from chitragupta.core.review.reader._render import STALE, _nth, render_markdown
from chitragupta.core.review._reader_report import held
from chitragupta.core.review._reader_settled import open_findings
from chitragupta.core.review.agenda import _accept
from chitragupta.core.draft.render_output import RenderRequest, render
from tests.core.review.reader_kit import (
    draft,
    uses_freely,
    DRAFT,
    KEY,
    correction,
    filed_ids,
    made_card,
    read_as,
    report_json,
    shown,
    wording,
)
from tests.document_schemas import assert_matches_schema

FILED = datetime(2026, 12, 1, 10, 5, tzinfo=UTC)


def raw(draft):
    return json.loads(report_json(draft).read_text(encoding="utf-8"))


def test_open_findings_are_neither_gone_nor_known_and_a_dismissed_one_is_left_to_the_agenda(draft):
    said = [wording(), wording("cheap", term=None), correction(), wording("state machine", "FSM")]
    found = read_as(draft, said)["findings"]
    uses_freely("broker")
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


@pytest.mark.parametrize("alone", [False, True])
def test_a_report_filed_with_the_old_field_still_opens(draft, alone):
    made_card("other")
    found = read_as(draft, [wording(), correction()])
    whole = raw(draft)
    old = {**whole, "parts": [{**part, "alone": alone} for part in whole["parts"]]}
    assert held(old) == held(whole)
    report_json(draft).write_text(json.dumps(old), encoding="utf-8")
    opened = shown(draft)
    assert opened["findings"] == found["findings"] and len(opened["findings"]) == 2
    assert opened["parts"] == found["parts"] and opened["settled"] == {}
    assert_matches_schema(json.loads(json.dumps(opened)))
    section = read_as(draft, [wording("cheap", term=None)], section="Cost")
    assert [(part["card"], part["section"]) for part in section["parts"]] == [
        ("mine", None),
        ("mine", "Cost"),
    ]
    assert [finding["quote"] for finding in section["findings"]] == ["cheap"]
    assert filed_ids(read_as(draft, [], card="other")) == filed_ids(section)
    assert all("alone" not in part for part in raw(draft)["parts"])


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
    text = render_markdown(found, found, FILED)
    assert "Read: the whole draft. 3 wording, 1 correction." in text
    assert text.index("### Corrections") < text.index("### Wording")
    assert "The card: `Explain at first use.`" in text and "Instead: `920 bit/s`" in text
    uses_freely("broker")
    _accept.write(draft, [{"id": found["findings"][1]["id"]}], "command")
    after = DRAFT.replace("cheap", "dear")
    draft.write_text(after, encoding="utf-8")
    after = shown(draft)
    text = render_markdown(after, after, FILED)
    assert "1 wording, 0 corrections, 2 settled" in text
    assert "`broker`): the card lists the term under Use freely" in text and "): dismissed" in text
    assert "### Corrections" not in text and "cheap" not in text
    assert "Stale: the draft changed since." in text


def test_a_part_read_of_one_section_says_so(draft):
    found = read_as(draft, [], section="Cost")
    assert "Read: the section `Cost`. 0 wording, 0 corrections." in render_markdown(
        found, found, FILED
    )


def test_every_reason_a_part_is_stale_has_words():
    assert set(STALE) == set(get_args(_reader_report.Why))


ATTACK = r"\directlua{os.exit()} $\directlua{x}$ ``` `x`{=latex} <script>y</script> # [a](b)"


def attacked(draft):
    draft.write_text(f"# T\n\n## Cost {ATTACK}\n\n{ATTACK} here.\n", encoding="utf-8")
    section = _reader_report.now(draft).text.split("## ")[1].split("\n")[0]
    words = {name: f"{name} {ATTACK}" for name in ("term", "why", "fix", "rule")}
    said = [wording(f"{ATTACK} here", **words), correction(f"{ATTACK} here", **words)]
    found = read_as(draft, said, section=section)
    assert found["dropped"] == [] and len(found["findings"]) == 2
    line = dict.fromkeys(("term", "definition", "title", "unit", "sentence"), ATTACK)
    return {**found, "glossary": [line]}


def test_every_word_a_reader_wrote_is_one_code_span(draft):
    found = attacked(draft)
    text = render_markdown(found, found, FILED)
    # term, why and fix twice, the quote twice, one rule, the section, and three of the glossary.
    assert text.count("\\directlua{os") == text.count("````") // 2 == 13
    for line in text.split("\n"):
        assert "\\directlua" not in "".join(line.split("````")[::2])
    assert not any(after.startswith("{") for after in text.split("````")[::2])


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
def test_no_word_a_reader_wrote_is_live_in_the_latex(draft):
    found = attacked(draft)
    config.BIB_FILE_PATH.write_text("", encoding="utf-8")
    report = config.REVIEW_DIR / "attack.md"
    report.write_text(render_markdown(found, found, FILED), encoding="utf-8")
    out = render(RenderRequest(str(report), "tex", output_dir=config.REVIEW_DIR)).read_text(
        encoding="utf-8"
    )
    body = out.split("\\begin{document}", 1)[1]
    assert "directlua" in body and "=latex" in body
    assert "\\directlua" not in body and "\\href" not in body


def test_a_filed_row_whose_card_or_id_could_be_markup_is_not_printed_as_it(draft):
    read_as(draft, [wording()])
    whole = raw(draft)
    for name in ("parts", "findings"):
        rows = [{**whole[name][0], "card": f"mine {ATTACK}"}]
        assert getattr(held({**whole, name: rows}), name) == []
    found = {**shown(draft)}
    found["findings"] = [{**found["findings"][0], "id": ATTACK}]
    line = next(x for x in render_markdown(found, found, FILED).split("\n") if "**line" in x)
    assert "\\directlua" not in "".join(line.split("````")[::2])


def test_a_heading_after_the_first_of_its_title_is_counted():
    said = {1: "", 2: "2nd", 3: "3rd", 4: "4th", 11: "11th", 12: "12th", 13: "13th", 21: "21st"}
    assert {n: _nth(n).strip(" ()") for n in said} == said
