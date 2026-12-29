import pytest

from chitragupta.core import config
from chitragupta.core.draft.carry import Answers
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.refusals import UsageRefused
from tests.core.draft.carry.conftest import extend

TWO = "2. Keeping the twin true"
DEFINES = "A Digital Twin (DT) mirrors one asset.\n\n"
USES = "Every DT keeps its state in step.\n\n"
NEVER = (
    'The carried text uses DT, which the target never expands as "Name (DT)"; '
    "expand it at its first use."
)


def _put(path, anchor, block):
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(anchor, block + anchor, 1), encoding="utf-8", newline="\n")


@pytest.fixture
def uses_dt(sample, monkeypatch):
    monkeypatch.setattr(config, "ACRONYMS_PATH", config.ACRONYMS_DEFAULT_PATH)
    _put(sample.survey, "## 2. Keeping", DEFINES)
    _put(sample.survey, "Trust is behavioural", USES)
    return sample


def test_an_acronym_the_target_never_expands_is_a_warning_and_a_checklist_line(uses_dt):
    plan = plan_carry(uses_dt.survey, uses_dt.chapter, Request(section=TWO))
    assert NEVER in plan.warnings and NEVER in plan.checklist


def test_an_acronym_used_before_the_targets_first_expansion_is_a_warning(uses_dt):
    _put(uses_dt.chapter, "## Summary", DEFINES)
    plan = plan_carry(
        uses_dt.survey, uses_dt.chapter, Request(section=TWO, before="3.1 Motivation")
    )
    [found] = [w for w in plan.warnings if "DT" in w]
    assert found == (
        "The carried text uses DT at line 21, before the target first expands it at line 108; "
        "move the expansion to the first use."
    )
    assert found in plan.checklist


def test_an_acronym_the_target_expands_before_the_carried_use_does_not_warn(uses_dt):
    _put(uses_dt.chapter, "## 3.1 Motivation", DEFINES)
    plan = plan_carry(uses_dt.survey, uses_dt.chapter, Request(section=TWO))
    assert not [w for w in plan.warnings + plan.checklist if "DT" in w]


def test_an_acronym_the_carried_text_expands_itself_does_not_warn(sample):
    _put(sample.survey, "Trust is behavioural", DEFINES + USES)
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert not [w for w in plan.warnings if "DT" in w]


def test_a_vocabulary_acronym_needs_no_expansion_and_an_unused_one_is_not_named(sample):
    _put(
        sample.survey,
        "## 2. Keeping",
        "A Portable Document Format (PDF) and a Digital Twin (DT).\n\n",
    )
    _put(sample.survey, "Trust is behavioural", "Each PDF is kept.\n\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert not [w for w in plan.warnings if "PDF" in w or "DT" in w]


def test_a_glossary_acronym_the_carried_text_uses_unexpanded_is_named(sample):
    extend(sample)
    _put(sample.survey, "Trust is behavioural", "The RT bounds each read.\n\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert any(w.startswith("The carried text uses RT") for w in plan.warnings)


def test_a_per_block_answer_overrides_on_ref_for_that_block_only(sample):
    extend(sample)
    answers = Answers(refs=(("table strategies", "leave"),))
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO, answers=answers))
    assert plan.brought == []
    assert [(c["subject"], c["taken"]) for c in plan.choices] == [("table strategies", "leave")]
    cut = Answers(on_ref="cut", refs=(("table strategies", "bring"),))
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO, answers=cut))
    assert [(c["subject"], c["taken"]) for c in plan.choices] == [
        ("table strategies", "bring"),
        ("equation staleness", "cut"),
    ]


def test_a_bad_per_block_answer_is_bad_usage():
    with pytest.raises(UsageRefused, match="--on-ref takes one of bring, cut, leave, not 'drop'"):
        Answers(refs=(("table strategies", "drop"),))
