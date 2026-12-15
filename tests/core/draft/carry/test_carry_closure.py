import pytest

from chitragupta.core.draft.carry import CarryRefused
from chitragupta.core.draft.carry.closure import MAX_BROUGHT, carried
from chitragupta.core.draft.carry import Answers
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.carry.selection import select
from tests.core.draft.carry.conftest import CITES_TABLE, EQUATION, TABLE, extend

TWO = "2. Keeping the twin true"
FIVE = "5. Gaps"


def _carried(text, value, **answers):
    chosen = select(text, "x.md", None, value)
    return carried(text, chosen, Answers(**answers))


def test_a_cited_table_and_the_equation_its_caption_cites_are_brought_after_their_citer(sample):
    extend(sample)
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert plan.brought == [("table", "strategies"), ("equation", "staleness")]
    assert CITES_TABLE + "\n" + TABLE + "\n" + EQUATION + "\nTrust is" in plan.text
    assert [(c["subject"], c["taken"], c["default"], c["flag"]) for c in plan.choices] == [
        ("table strategies", "bring", True, "--on-ref"),
        ("equation staleness", "bring", True, "--on-ref"),
    ]
    assert plan.math == ["s = t_r - t_w", "t_r", "t_w"]
    log = "".join(plan.appends.values())
    assert "Brought along, as the carried text cites them: table strategies, equation" in log


def test_cut_takes_the_references_out_and_leave_keeps_them_unresolved(sample):
    extend(sample)
    cut = plan_carry(
        sample.survey, sample.chapter, Request(section=TWO, answers=Answers(on_ref="cut"))
    )
    assert "tableref" not in cut.text and "| Strategy |" not in cut.text
    assert cut.brought == []
    assert "References to table strategies were cut from the text." in cut.checklist
    left = plan_carry(
        sample.survey, sample.chapter, Request(section=TWO, answers=Answers(on_ref="leave"))
    )
    assert "<!-- tableref: strategies -->" in left.text and "| Strategy |" not in left.text
    assert any("prints unresolved" in item for item in left.checklist)
    assert left.choices[0]["others"] == ["bring", "cut"]


def test_a_reference_the_source_never_declares_is_a_warning():
    text = "Para cites <!-- figureref: nowhere -->.\n"
    found = _carried(text, "1-1")
    assert found.text == text
    assert found.warnings == [
        "The carried text cites figure nowhere, which the source does not declare."
    ]


def test_leave_warns_when_the_target_declares_the_same_id(sample):
    extend(sample)
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(
        chapter + "\n" + _table("strategies", "Theirs."), "utf-8", newline="\n"
    )
    left = plan_carry(
        sample.survey, sample.chapter, Request(section=TWO, answers=Answers(on_ref="leave"))
    )
    said = (
        "table strategies stays behind, and the target declares its own table strategies: "
        "the reference will print the target's block."
    )
    assert said in left.warnings and said in left.checklist
    assert not any("prints unresolved" in item for item in left.checklist)


def test_an_undeclared_reference_the_target_declares_warns_it_prints_the_targets_block():
    text = "Para cites <!-- figureref: nowhere -->.\n"
    chosen = select(text, "x.md", None, "1-1")
    found = carried(text, chosen, Answers(), "<!-- figure: figures/nowhere -->\n")
    assert found.warnings == [
        "The carried text cites figure nowhere, which the source does not declare; "
        "the target declares its own, so the reference will print the target's block."
    ]


def _table(name, caption="A table."):
    return f"| a |\n| --- |\n| 1 |\n\n: {caption}\n<!-- table: {name} -->\n"


def test_more_than_the_cap_of_brought_blocks_refuses_the_carry():
    names = [f"t{n}" for n in range(MAX_BROUGHT + 1)]
    cites = " ".join(f"<!-- tableref: {name} -->" for name in names)
    text = cites + "\n\n" + "\n".join(_table(name) for name in names)
    with pytest.raises(CarryRefused, match="more than 20"):
        _carried(text, "1-1")
    assert len(_carried(text.replace(" <!-- tableref: t20 -->", ""), "1-1").brought) == 20


def test_a_cycle_ends_and_a_block_cited_twice_is_brought_once():
    text = (
        "One <!-- tableref: a --> and <!-- tableref: b -->.\n\n"
        "Two <!-- tableref: a -->.\n\n"
        + _table("a", "Sees <!-- tableref: b -->.")
        + "\n"
        + _table("b", "Sees <!-- tableref: a -->.")
    )
    found = _carried(text, "1-3")
    assert found.brought == [("table", "a"), ("table", "b")]
    assert found.text.count("<!-- table: a -->") == 1
    assert found.text.index("<!-- table: b -->") < found.text.index("Two")


def test_a_block_inside_the_selection_is_not_brought_and_a_last_line_gets_its_newline():
    text = "See <!-- tableref: a --> and <!-- tableref: b -->.\n\n" + _table("a") + "\n"
    text += _table("b").rstrip("\n")
    found = _carried(text, "1-7")
    assert found.brought == [("table", "b")]
    assert found.text == (
        "See <!-- tableref: a --> and <!-- tableref: b -->.\n\n" + _table("b") + "\n" + _table("a")
    )


def test_two_blocks_brought_by_one_citer_are_separated_by_a_blank_line():
    text = (
        "See <!-- tableref: a --> and <!-- tableref: b -->.\n\n" + _table("a") + "\n" + _table("b")
    )
    found = _carried(text, "1-1")
    assert found.text == "See <!-- tableref: a --> and <!-- tableref: b -->.\n\n" + _table(
        "a"
    ) + "\n" + _table("b")


def test_a_move_keeps_a_moved_table_that_staying_text_still_cites(sample):
    text = extend(sample)
    sample.survey.write_text(
        text.replace("## 6. Conclusion", "See <!-- tableref: strategies -->.\n\n## 6. Conclusion"),
        encoding="utf-8",
        newline="\n",
    )
    plan = plan_carry(
        sample.survey, sample.chapter, Request(section="3. Using the state stream", move=True)
    )
    source = plan.writes[sample.survey].decode("utf-8")
    assert "## 3. Using" not in source
    assert TABLE in source and TABLE in plan.text
    assert plan.choices[-1]["choice"] == "still cited in the source"
    assert plan.choices[-1]["taken"] == "keep"


def test_cut_and_refuse_answer_a_moved_block_staying_text_cites(sample):
    text = extend(sample)
    sample.survey.write_text(
        text.replace("## 6. Conclusion", "See <!-- tableref: strategies -->.\n\n## 6. Conclusion"),
        encoding="utf-8",
        newline="\n",
    )
    section = "3. Using the state stream"
    cut = plan_carry(
        sample.survey,
        sample.chapter,
        Request(section=section, move=True, answers=Answers(on_left_ref="cut")),
    )
    source = cut.writes[sample.survey].decode("utf-8")
    assert "tableref: strategies" not in source and "| Strategy |" not in source
    assert [c["taken"] for c in cut.choices if c["flag"] == "--on-left-ref"] == ["cut"]
    with pytest.raises(CarryRefused, match="--on-left-ref keep or cut"):
        plan_carry(
            sample.survey,
            sample.chapter,
            Request(section=section, move=True, answers=Answers(on_left_ref="refuse")),
        )


def test_a_kept_block_keeps_what_it_cites_in_the_selection_too():
    from chitragupta.core.draft.carry.closure import source_after_move
    from chitragupta.core.draft.carry.selection import Span

    text = (
        "## A\n\n"
        + _table("a", "Sees <!-- tableref: b -->.")
        + "\n"
        + _table("b")
        + "\nGone.\n\n## B\n\nCites <!-- tableref: a -->.\n"
    )
    choices = []
    new = source_after_move(text, Span(1, 18), "keep", choices, lambda _: False)
    assert new.startswith(_table("a", "Sees <!-- tableref: b -->.") + "\n" + _table("b"))
    assert "Gone." not in new and "## A" not in new
    assert [c["subject"] for c in choices] == ["table a", "table b"]


def test_a_cut_on_a_move_names_each_reference_once():
    from chitragupta.core.draft.carry.closure import source_after_move
    from chitragupta.core.draft.carry.selection import Span

    text = "## A\n\n" + _table("a") + "\n## B\n\n<!-- tableref: a --> <!-- tableref: a -->\n"
    choices = []
    new = source_after_move(text, Span(1, 8), "cut", choices, lambda _: False)
    assert new == "## B\n\n \n"
    assert len(choices) == 1


def test_an_answer_for_a_block_reached_only_through_one_left_behind_is_named_unused(sample):
    extend(sample)
    answers = Answers(refs=(("table strategies", "leave"), ("equation staleness", "bring")))
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO, answers=answers))
    assert plan.brought == []
    said = (
        "--ref equation staleness=bring was not used: the selection reaches it only through "
        "a block left behind."
    )
    assert said in plan.warnings
