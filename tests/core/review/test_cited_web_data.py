import pytest

from tests.fixtures.cited import make_web_data


@pytest.mark.usefixtures("ledger_con")
def test_the_front_end_tests_places_are_the_ones_the_core_sends():
    assert make_web_data.TARGET.read_text(encoding="utf-8") == make_web_data.rendered(), (
        "out of date: run `python -m tests.fixtures.cited.make_web_data`"
    )


def test_every_sample_draft_is_among_them():
    names = {path.name for path in make_web_data.DRAFTS}
    assert {"survey.md", "trust-chapter.tex", "ch-staleness.md", "shapes.md"} <= names
