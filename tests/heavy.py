import pytest

_SURVEY = "content/drafts/dt-overview/survey.md"
_READ = "test_each_read_route_answers_what_the_cli_prints"
_AUTHORED = "test_each_tier_4_route_writes_what_its_cli_line_writes"
_WRITE = "test_each_write_route_answers_and_writes_what_the_cli_does"
_NO_WRITE = "test_no_view_changes_a_file_under_the_project_but_the_named_caches"
_BASELINE = "content/review/dt-overview/survey.agenda.json"

HEAVY = frozenset(
    {
        (
            "test_parity_read",
            "test_a_server_started_in_another_directory_resolves_every_path_against_the_root",
        ),
        (
            "test_parity_read",
            "test_reads_while_another_process_holds_the_pipeline_lock_answer_as_the_cli",
        ),
        ("test_parity_read", "test_answers_follow_a_corpus_change_made_by_another_process"),
        ("test_parity_read", "test_every_case_sent_at_once_answers_as_the_cli_one_call_at_a_time"),
        ("test_parity_read", f"{_READ}[63: review verbatim scan {_SURVEY}]"),
        (
            "test_parity_authored",
            f"{_AUTHORED}[123: review agenda {_SURVEY} --unaccept {{finding}}]",
        ),
        ("test_parity_authored", f"{_AUTHORED}[83: review agenda {_SURVEY} --accept {{finding}}]"),
        (
            "test_parity_write",
            f"{_WRITE}[82: review agenda {_SURVEY} --baseline {_BASELINE} --formats md]",
        ),
        ("test_read_no_write", f"{_NO_WRITE}[63: review verbatim scan {_SURVEY}]"),
        ("test_read_no_write", f"{_NO_WRITE}[77: review support {_SURVEY}]"),
    }
)


def is_heavy(module: str, name: str) -> bool:
    return (module, name) in HEAVY


def pytest_collection_modifyitems(items):
    for item in items:
        if is_heavy(item.module.__name__.rpartition(".")[2], item.name):
            item.add_marker(pytest.mark.heavy)
