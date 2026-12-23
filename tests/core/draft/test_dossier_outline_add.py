import json

import pytest

from chitragupta.core.draft.dossier._outline import Pick, parse
from chitragupta.core.draft.dossier._outline_add import TWICE, add_lines
from chitragupta.core.refusals import Conflict, NotFound
from tests.conftest import REPO_ROOT
from tests.core.draft.query_kit import OVERVIEW, SYNC

CASES = json.loads(
    (REPO_ROOT / "tests" / "fixtures" / "outline_query_cases.json").read_text("utf-8")
)
ONE = Pick(OVERVIEW, 1, "Data flows.")
TWO = Pick(SYNC, None, "State drifts.")
OUTLINE = """\
# Mine

## Failure modes

brief: why twins drift

claim: they drift
in two ways

queries:
- drift

picks:
- `sample_dt_factory_2022`, p. 2: A shadow.

## Gaps

brief: none
"""


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_a_query_goes_where_the_outline_step_put_it(case):
    assert add_lines(case["text"], case["heading"], case["query"], []).text == case["after"]


def test_a_query_and_picks_are_added_together_and_named():
    added = add_lines(OUTLINE, "Gaps", "stale twin", [ONE, TWO])
    assert added.text.endswith(
        "brief: none\n\nqueries:\n- stale twin\n\npicks:\n"
        f"- `{OVERVIEW}`, p. 1: Data flows.\n- `{SYNC}`, p. ?: State drifts.\n"
    )
    assert added.queries == ["- stale twin"]
    assert added.picks == [f"- `{OVERVIEW}`, p. 1: Data flows.", f"- `{SYNC}`, p. ?: State drifts."]


def test_a_crlf_outline_keeps_its_line_ends():
    text = OUTLINE.replace("\n", "\r\n")
    for heading in ("Failure modes", "Gaps"):
        added = add_lines(text, heading, "stale twin", [ONE])
        assert "\n" not in added.text.replace("\r\n", "")


@pytest.mark.parametrize("heading", ["Failure modes", "Gaps"])
def test_the_parser_reads_back_what_was_added(heading):
    before, after = (
        parse(OUTLINE),
        parse(add_lines(OUTLINE, heading, "stale twin", [ONE, TWO]).text),
    )
    assert after.sections[heading].queries == [*before.sections[heading].queries, "stale twin"]
    assert after.sections[heading].picks == [*before.sections[heading].picks, ONE, TWO]
    said = [[(s.brief, s.claims) for s in found.sections.values()] for found in (before, after)]
    assert said[0] == said[1]
    assert after.problems == before.problems


@pytest.mark.parametrize("heading", ["Failure modes", "Gaps"])
def test_every_old_line_survives_in_order(heading):
    after = iter(add_lines(OUTLINE, heading, "stale twin", [ONE]).text.splitlines())
    assert all(line in after for line in OUTLINE.splitlines())


def test_adding_the_same_things_again_adds_nothing():
    once = add_lines(OUTLINE, "Gaps", "stale twin", [ONE])
    assert add_lines(once.text, "Gaps", "stale  twin", [ONE]) == (once.text, [], [])


def test_the_same_pick_twice_in_one_call_is_one_line():
    assert len(add_lines(OUTLINE, "Gaps", None, [ONE, ONE]).picks) == 1


def test_no_query_adds_picks_alone():
    added = add_lines(OUTLINE, "Gaps", None, [ONE])
    assert (added.queries, len(added.picks)) == ([], 1)
    assert "queries:" not in added.text[added.text.index("## Gaps") :]


def test_a_heading_there_twice_is_refused():
    with pytest.raises(Conflict) as exc:
        add_lines(OUTLINE + "\n## Gaps\n", "Gaps", "q", [])
    assert str(exc.value) == TWICE.format(heading="Gaps")


def test_a_heading_that_is_not_there_is_refused():
    with pytest.raises(NotFound, match="no section `Mine`"):
        add_lines(OUTLINE, "Mine", "q", [])


def test_a_section_that_ends_in_an_open_comment_is_refused():
    with pytest.raises(Conflict, match="never closed"):
        add_lines("## Gaps\n\nbrief: b\n<!-- later\nclaim: x\n", "Gaps", "q", [])
