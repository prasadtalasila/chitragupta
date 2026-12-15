import pytest

from chitragupta.core.draft.carry import Answers, CarryRefused
from chitragupta.core.draft.carry.math_rows import parsed, with_rows
from chitragupta.core.draft.carry.plan import Request, plan_carry
from tests.core.draft.carry.conftest import EQUATION, USES_SPANS, extend

FIVE = "5. Gaps"
ROWS = "| ASCII in the draft | LaTeX |\n| --- | --- |\n"


def _math(sample, draft):
    return sample.dossier(draft) / "math.md"


def _uncited(sample):
    text = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        text.replace(" judged by <!-- equationref: staleness -->", ""),
        "utf-8",
        newline="\n",
    )
    return text


def _written(plan, path):
    return plan.writes[path].decode("utf-8")


def test_a_target_without_math_md_gets_one_with_every_row_the_carried_text_uses(sample):
    extend(sample)
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE))
    path = _math(sample, sample.chapter)
    assert path in plan.created
    assert _written(plan, path) == (
        ROWS + "| `s = t_r - t_w` | `s = t_r - t_w` |\n| `t_r` | `t_r` |\n| `t_w` | `t_w` |\n"
        "\n## Not mathematics\n\n| Code in the draft |\n| --- |\n| `404` |\n"
        "\n## Symbols\n\n| Symbol | Meaning |\n| --- | --- |\n"
        "| `t_r` | **Read time (RT)** |\n| `t_w` | **Staleness**, its write time |\n"
    )
    assert plan.math == ["s = t_r - t_w", "t_r", "t_w", "404"]
    assert any("inline as $...$" in w for w in plan.warnings)
    assert "math.md rows: `s = t_r - t_w`, `t_r`, `t_w`, `404`." in "".join(plan.appends.values())


def test_rows_go_after_the_target_rows_of_each_table(sample):
    extend(sample)
    held = (
        ROWS + "| `B` | `B` |\n\n## Not mathematics\n\n| Code in the draft |\n| --- |\n| `200` |"
        "\n\n## Symbols\n\n| Symbol | Meaning |\n| --- | --- |\n| `B` | the budget |"
    )
    _math(sample, sample.chapter).write_text(held, encoding="utf-8", newline="\n")
    new = _written(
        plan_carry(sample.survey, sample.chapter, Request(section=FIVE)),
        _math(sample, sample.chapter),
    )
    assert new == (
        ROWS + "| `B` | `B` |\n| `s = t_r - t_w` | `s = t_r - t_w` |\n| `t_r` | `t_r` |\n"
        "| `t_w` | `t_w` |\n\n## Not mathematics\n\n| Code in the draft |\n| --- |\n"
        "| `200` |\n| `404` |\n\n## Symbols\n\n| Symbol | Meaning |\n| --- | --- |\n"
        "| `B` | the budget |\n| `t_r` | **Read time (RT)** |\n| `t_w` | **Staleness**, its write time |\n"
    )


def test_a_row_the_target_holds_the_same_is_not_repeated_and_a_different_one_is_kept(sample):
    extend(sample)
    path = _math(sample, sample.chapter)
    path.write_text(ROWS + "| `t_r` | `t_r` |\n| `t_w` | `T_w` |\n", encoding="utf-8", newline="\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE))
    new = _written(plan, path)
    assert new.count("| `t_r` |") == 1 and "| `t_w` | `T_w` |" in new
    assert "| `t_w` | `t_w` |" not in new
    assert [(c["subject"], c["taken"], c["flag"]) for c in plan.choices] == [
        ("`t_w`", "target", "--on-math-conflict")
    ]


def test_skip_leaves_out_the_blocks_using_a_conflicting_span(sample):
    extend(sample)
    _math(sample, sample.chapter).write_text(
        ROWS + "| `t_r` | `T_r` |\n", encoding="utf-8", newline="\n"
    )
    plan = plan_carry(
        sample.survey,
        sample.chapter,
        Request(section=FIVE, answers=Answers(on_math_conflict="skip")),
    )
    assert "<!-- math -->" not in plan.text and "`t_r`" not in plan.text
    assert "Three gaps stand out." in plan.text
    assert plan.choices[0]["taken"] == "skip" and not plan.choices[0]["default"]


def test_skip_refuses_when_nothing_is_left_and_keeps_skipped_blocks_in_a_moved_source(sample):
    extend(sample)
    text = _uncited(sample)
    _math(sample, sample.chapter).write_text(
        ROWS + "| `404` | `404` |\n", encoding="utf-8", newline="\n"
    )
    line = text.splitlines().index(USES_SPANS.rstrip()) + 1
    skip = Answers(on_math_conflict="skip")
    with pytest.raises(CarryRefused, match="maps differently"):
        plan_carry(sample.survey, sample.chapter, Request(blocks=f"{line}-{line}", answers=skip))
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE, move=True, answers=skip))
    source = _written(plan, sample.survey)
    assert USES_SPANS in source and "## 5. Gaps" not in source
    assert EQUATION not in source


def test_code_and_mathematics_disagreeing_either_way_is_a_conflict(sample):
    extend(sample)
    path = _math(sample, sample.chapter)
    path.write_text(
        ROWS + "| `404` | `404` |\n\n## Not mathematics\n\n| Code |\n| --- |\n| `t_r` |\n",
        "utf-8",
        newline="\n",
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE))
    assert sorted(c["subject"] for c in plan.choices) == ["`404`", "`t_r`"]
    assert "| `t_r` | `t_r` |" not in _written(plan, path)


def test_a_new_row_that_makes_a_target_span_a_gap_is_reported(sample):
    extend(sample)
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(
        chapter.replace("## Exercises", "The budget `B`.\n\n## Exercises"),
        "utf-8",
        newline="\n",
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE))
    assert any("[math] gap in the target: `B`" in w for w in plan.warnings)
    assert any(item.startswith("Give the target a math.md row") for item in plan.checklist)


def test_carried_inline_mathematics_into_a_mapped_target_warns(sample):
    survey = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        survey.replace("Three gaps", "With $x$, three gaps"), "utf-8", newline="\n"
    )
    _math(sample, sample.chapter).write_text(
        ROWS + "| `B` | `B` |\n", encoding="utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE))
    assert any("writes $x$ inline" in w for w in plan.warnings)
    assert plan.math == []


def test_a_move_removes_the_rows_the_source_no_longer_uses(sample):
    extend(sample)
    _uncited(sample)
    scope = sample.dossier(sample.survey) / "scope.md"
    scope.write_text(
        scope.read_text(encoding="utf-8") + "- **Write time** -- `t_w`.\n", "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=FIVE, move=True))
    left = _written(plan, _math(sample, sample.survey))
    assert "`s = t_r - t_w`" not in left and "| `404` |" not in left
    assert "| `t_r` |" not in left
    assert "| `t_w` | `t_w` |" in left and "| `t_w` | **Staleness**" in left
    log = plan.appends[sample.dossier(sample.survey) / "revisions.md"]
    assert "math.md rows removed: `s = t_r - t_w`, `t_r`, `404`." in log


def test_a_symbols_section_without_rows_and_a_file_without_a_mapping_table():
    text = "# Maths\n\n## Symbols\n\nWords.\n\n## Other\n"
    assert with_rows(text, "symbols", ["| `x` | ex |"]) == (
        "# Maths\n\n## Symbols\n\nWords.\n\n| Symbol | Meaning |\n| --- | --- |\n| `x` | ex |\n"
        "\n## Other\n"
    )
    assert with_rows("# Maths\n\n## Symbols\n", "rows", ["| `x` | `x` |"]).startswith(
        "# Maths\n\n" + ROWS + "| `x` | `x` |\n\n## Symbols"
    )
    assert with_rows("# Maths\n", "code", ["| `x` |"]).endswith("| --- |\n| `x` |\n")
    assert parsed("## Symbols\n| `x` | ex |").symbols == {"x": 1}


def test_a_symlinked_math_md_in_the_target_is_refused(sample, tmp_path):
    extend(sample)
    outside = tmp_path / "math.md"
    outside.write_text("", encoding="utf-8", newline="\n")
    _math(sample, sample.chapter).symlink_to(outside)
    with pytest.raises(CarryRefused, match="symlink"):
        plan_carry(sample.survey, sample.chapter, Request(section=FIVE))
