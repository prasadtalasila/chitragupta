import dataclasses

import pytest
from _parity_cases import Case, JobCase, NoRoute, Only
from _parity_census import (
    bad_exclusions,
    bad_agent_proofs,
    bad_proofs,
    job_problems,
    label,
    missing_routes,
    unaccounted_rows,
    unaccounted_routes,
    unrowed_leaves,
)
from _parity_exclusions import NO_ROUTE, WEBAPP_ONLY
from _parity_run import CORE_THREAD, Call, proven

from chitragupta.cli import command_help
from chitragupta.core.policy import rows, scope
from chitragupta.core.policy.rows import Row
from tests.cli._census import leaves
from tests.conftest import REPO_ROOT

ROWS = rows.ROWS
ROUTED = {row.number for row in ROWS} - set(NO_ROUTE)
PLANTED = Row(999, "draft frobnicate", 1)
APP = {("GET", "/api/draft/gate"), ("POST", "/api/draft/render")}


def _case(row, method="GET", path="/api/draft/gate"):
    return Case(row=row, method=method, path=path, request={}, argv=())


def test_a_verb_added_to_the_help_tree_with_no_row_is_named(monkeypatch):
    monkeypatch.setitem(command_help.HELP["draft"][1], "frobnicate", "x")
    found = unrowed_leaves(leaves(), ROWS)
    assert found == [
        "`draft frobnicate` is a leaf of `chitragupta --help` with no row in "
        "chitragupta/core/policy/rows.py"
    ]


def test_a_row_with_no_case_and_no_exclusion_is_named_with_its_tiers_issue():
    (found,) = unaccounted_rows((*ROWS, PLANTED), ROUTED, NO_ROUTE)
    assert found.startswith("row 999 `draft frobnicate` (tier 1, #1269's tier) has no webapp")
    assert "_parity_exclusions.py" in found and "Case" in found


def test_a_new_mode_on_a_routed_verb_is_named_by_its_flag():
    mode = Row(999, "draft render", 2, rows._when(frobnicate=True), flags=("--frobnicate",))
    (found,) = unaccounted_rows((*ROWS, mode), ROUTED, NO_ROUTE)
    assert "`draft render --frobnicate` (tier 2, #1270's tier)" in found


def test_a_mode_with_no_flag_is_labelled_by_its_argument():
    assert label(rows.BY_NUMBER[88]) == "init --dry-run"
    assert label(rows.BY_NUMBER[1]) == "corpus sync"


def test_a_mode_set_by_a_false_argument_labels_the_flag_on_the_base_row():
    assert label(rows.BY_NUMBER[91]) == "figure sync"
    assert label(rows.BY_NUMBER[92]) == "figure sync --check"


def test_an_exclusion_for_a_routed_row_is_stale():
    (found,) = unaccounted_rows(ROWS, ROUTED | {21}, NO_ROUTE)
    assert found == "row 21 has a route now: remove it from NO_ROUTE"


@pytest.mark.parametrize(
    "planted, expected",
    [
        ({10: NoRoute("CLI_ONLY", "x")}, "row 10 is CLI_ONLY but is tier 1, not X"),
        ({**NO_ROUTE, 7: NoRoute("POSTPONED", "x", "soon")}, "row 7 is POSTPONED with no issue"),
        ({**NO_ROUTE, 7: NoRoute("POSTPONED", " ", "#1277")}, "row 7 gives no reason"),
        ({**NO_ROUTE, 21: NoRoute("PREVIEW", "x", shows=20)}, "row 21 shows row 20"),
        ({**NO_ROUTE, 114: NoRoute("FIELD", "x", shows=10)}, "row 114 is a field of row 10"),
        ({**NO_ROUTE, 114: NoRoute("FIELD", "x")}, "row 114 is a field of row None"),
        ({**NO_ROUTE, 114: NoRoute("FIELD", "nope", shows=113)}, "row 114 names nope"),
        ({**NO_ROUTE, 109: NoRoute("AGENT", "x")}, "row 109 is AGENT but is tier 4 or names"),
        ({**NO_ROUTE, 10: NoRoute("AGENT", "x", proof="a::b")}, "row 10 is AGENT but is tier 1"),
        ({**NO_ROUTE, 21: NoRoute("FROB", "x")}, "row 21 has the unknown kind FROB"),
        ({**NO_ROUTE, 999: NoRoute("POSTPONED", "x", "#1")}, "row 999 is not in rows.py"),
    ],
)
def test_each_exclusion_rule_is_checked(planted, expected):
    assert any(found.startswith(expected) for found in bad_exclusions(ROWS, planted, ROUTED))


def test_a_tier_x_row_missing_from_the_exclusions_is_named():
    planted = {number: entry for number, entry in NO_ROUTE.items() if number != 90}
    assert "row 90 is tier X and must be CLI_ONLY" in bad_exclusions(ROWS, planted, ROUTED)


def test_the_real_exclusions_hold():
    assert bad_exclusions(ROWS, NO_ROUTE, ROUTED) == []


def test_a_case_whose_route_or_row_is_gone_is_named():
    found = missing_routes([_case(10, path="/api/draft/gone"), _case(999)], APP, ROWS)
    assert found == [
        "10: GET /api/draft/gone, which a case names, is not a route of the app",
        "999: names row 999, which rows.py does not hold",
    ]


def test_a_route_with_no_case_and_no_reason_is_named():
    app = APP | {("POST", "/api/draft/frobnicate")}
    (found,) = unaccounted_routes(app, set(APP), {})
    assert found.startswith("POST /api/draft/frobnicate serves no row and is not in WEBAPP_ONLY")


def test_a_webapp_only_entry_for_a_gone_route_or_one_with_a_case_is_named():
    only = {
        ("GET", "/api/gone"): Only("SUPPORT", "x"),
        ("GET", "/api/draft/gate"): Only("SUPPORT", "x"),
    }
    found = unaccounted_routes(APP, set(APP), only)
    assert "GET /api/gone is in WEBAPP_ONLY but is not a route of the app" in found
    assert "GET /api/draft/gate serves a row: remove it from WEBAPP_ONLY" in found


def test_a_webapp_only_kind_outside_the_three_is_named():
    only = {("GET", "/api/draft/gate"): Only("HAND_EDIT", "x")}
    found = unaccounted_routes(APP, set(), only)
    assert "GET /api/draft/gate has the kind HAND_EDIT, not SESSION, SUPPORT or EDITOR" in found


def test_an_agent_proof_naming_a_missing_test_is_named():
    planted = {
        109: NoRoute("AGENT", "x", proof="tests/webapp/test_webapp_draft_text.py::test_no_such"),
        21: NoRoute("PREVIEW", "x", shows=22),
    }
    assert bad_agent_proofs(planted, REPO_ROOT) == [
        "row 109: its proof tests/webapp/test_webapp_draft_text.py::test_no_such does not exist"
    ]


def test_a_proof_naming_a_missing_test_is_named():
    only = {
        ("POST", "/api/draft/text"): dataclasses.replace(
            WEBAPP_ONLY[("POST", "/api/draft/text")],
            proof="tests/webapp/test_webapp_draft_text.py::test_no_such_test",
        )
    }
    assert bad_proofs(only, REPO_ROOT) == [
        "POST /api/draft/text: its proof tests/webapp/test_webapp_draft_text.py::"
        "test_no_such_test does not exist"
    ]
    assert bad_proofs(WEBAPP_ONLY, REPO_ROOT) == []


def test_a_job_case_whose_body_selects_another_row_is_named():
    (found,) = job_problems(
        [JobCase(1, "/api/corpus/sync", {"reparse": True, "confirmed": ["reparse"]})]
    )
    assert found == "1: POST /api/corpus/sync's command selects rows [1, 2], not row 1 alone"


def _call(verb, **arguments):
    return Call(verb, CORE_THREAD, scope.READ, arguments, ((), {}))


def test_a_case_whose_route_selects_another_mode_row_fails():
    case = _case(21, path="/api/draft/dossier/prune")
    with pytest.raises(AssertionError, match="selects rows"):
        proven(case, [_call("draft dossier prune", draft="d.md", apply=True)])


def test_a_case_whose_route_selects_its_base_row_when_it_names_a_mode_fails():
    case = _case(22, path="/api/draft/dossier/prune/apply")
    with pytest.raises(AssertionError, match="selects rows"):
        proven(case, [_call("draft dossier prune", draft="d.md", apply=False)])


def test_a_case_whose_route_selects_its_own_row_passes():
    assert proven(_case(22), [_call("draft dossier prune", draft="d.md", apply=True)])
    assert proven(_case(21), [_call("draft dossier prune", draft="d.md", apply=False)])
