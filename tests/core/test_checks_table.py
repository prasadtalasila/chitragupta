import pytest

from chitragupta.core import review
from chitragupta.core.checks_table import CHECKS
from chitragupta.core.draft.style import live

TIMINGS = {
    "typing": {"spelling"},
    "save": {"style", "quotation", "authorship", "provenance", "uncited", "synthesis"},
    "demand": {"figure", "coverage", "agenda", "verbatim", "support", "union", "digest", "reader"},
}


def test_it_names_every_review_aid_and_the_two_style_checks():
    assert set(CHECKS) == set(review.AIDS) | {"style", "spelling"}


@pytest.mark.parametrize("timing", sorted(TIMINGS))
def test_each_check_runs_when_the_design_says(timing):
    assert {name for name, check in CHECKS.items() if check.timing == timing} == TIMINGS[timing]


def test_every_typing_check_can_read_unsaved_text():
    assert set(live.ADAPTERS) == TIMINGS["typing"]


def test_nothing_on_demand_runs_by_itself():
    assert not any(c.default for c in CHECKS.values() if c.timing == "demand")
