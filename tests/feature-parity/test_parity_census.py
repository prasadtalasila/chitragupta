from collections import Counter

import _parity_cases_actions
import _parity_cases_authored
import _parity_cases_carry
import _parity_cases_pick
import _parity_cases_preferences
import _parity_cases_query
import _parity_cases_read
import _parity_cases_write
import pytest
from _parity_census import (
    app_routes,
    bad_exclusions,
    bad_agent_proofs,
    bad_proofs,
    job_problems,
    missing_routes,
    unaccounted_rows,
    unaccounted_routes,
    unrowed_leaves,
)
from _parity_exclusions import JOB_CASES, NO_ROUTE, WEBAPP_ONLY
from _parity_run import app_for

from chitragupta.core.policy import rows
from tests.cli._census import leaves
from tests.conftest import REPO_ROOT

CASES = (
    *_parity_cases_read.CASES,
    *_parity_cases_write.CASES,
    *_parity_cases_pick.CASES,
    *_parity_cases_query.CASES,
    *_parity_cases_actions.CASES,
    *_parity_cases_preferences.CASES,
    *_parity_cases_carry.CASES,
    *_parity_cases_authored.CASES,
)
ALWAYS_THERE = {
    ("POST", "/api/agent/prompt"),
    ("POST", "/api/corpus/sync"),
    ("POST", "/api/enrich"),
    ("POST", "/api/draft/book/assemble"),
}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    return app_routes(app_for(tmp_path_factory.mktemp("census")))


def _routed() -> set[int]:
    return {case.row for case in CASES} | {job.row for job in JOB_CASES}


def _served() -> set[tuple[str, str]]:
    cases = {(case.method, case.path) for case in CASES}
    return cases | {(job.method, job.path) for job in JOB_CASES}


def test_the_app_registers_the_agent_and_job_routes_the_census_reads(app):
    assert ALWAYS_THERE <= app


def test_every_leaf_of_the_help_tree_has_a_row():
    assert unrowed_leaves(leaves(), rows.ROWS) == []


def test_every_row_is_routed_or_excluded_never_both():
    assert unaccounted_rows(rows.ROWS, _routed(), NO_ROUTE) == []


def test_every_exclusion_has_a_kind_its_tier_allows_and_a_reason():
    assert bad_exclusions(rows.ROWS, NO_ROUTE, _routed()) == []


def test_every_case_names_a_route_of_the_app_and_a_row(app):
    assert missing_routes([*CASES, *JOB_CASES], app, rows.ROWS) == []


def test_every_api_route_serves_a_row_or_is_webapp_only_with_a_reason(app):
    assert unaccounted_routes(app, _served(), WEBAPP_ONLY) == []


def test_every_webapp_only_write_names_a_test_that_exists():
    assert bad_proofs(WEBAPP_ONLY, REPO_ROOT) == []


def test_every_agent_exclusion_names_a_test_that_exists():
    assert bad_agent_proofs(NO_ROUTE, REPO_ROOT) == []


def test_every_job_body_runs_the_command_of_its_row():
    assert job_problems(JOB_CASES) == []


def test_the_census_sizes_are_pinned():
    assert len(rows.ROWS) == 175
    assert len(_routed()) == 157
    assert Counter(entry.kind for entry in NO_ROUTE.values()) == {
        "CLI_ONLY": 6,
        "SETUP_MODE": 2,
        "AGENT": 2,
        "PREVIEW": 7,
        "FIELD": 1,
    }
    assert Counter(entry.kind for entry in WEBAPP_ONLY.values()) == {
        "SESSION": 13,
        "SUPPORT": 20,
        "EDITOR": 9,
    }
