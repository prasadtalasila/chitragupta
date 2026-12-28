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
            "test_reads_while_another_process_holds_the_pipeline_lock_answer_as_the_cli",
        ),
        ("test_parity_read", "test_answers_follow_a_corpus_change_made_by_another_process"),
        ("test_parity_read", "test_every_case_sent_at_once_answers_as_the_cli_one_call_at_a_time"),
        (
            "test_parity_authored",
            f"{_AUTHORED}[123: review agenda {_SURVEY} --unaccept {{finding}}]",
        ),
        ("test_parity_authored", f"{_AUTHORED}[83: review agenda {_SURVEY} --accept {{finding}}]"),
        (
            "test_parity_write",
            f"{_WRITE}[82: review agenda {_SURVEY} --baseline {_BASELINE} --formats md]",
        ),
        ("test_code_standards", "test_a_clean_tree_exits_zero_and_says_so"),
        ("test_code_standards", "test_json_from_the_command_line_emits_a_findings_list"),
        ("test_code_standards", "test_no_argument_scans_the_registered_roots"),
        ("test_dossier_backup_limits", "test_a_backup_of_96_000_files_is_listed_and_restored"),
        ("test_figure", "test_it_exits_zero_even_with_findings"),
        ("test_figure", "test_it_is_the_filed_document_then_what_was_written"),
        ("test_figure", "test_two_runs_over_an_unchanged_draft_are_byte_identical"),
    }
)

# Every case of these is skipped, since a test a pull request does run covers the same cases at once.
COVERED_AT_ONCE = {
    (
        "test_parity_read",
        _READ,
    ): "test_a_server_started_in_another_directory_resolves_every_path_against_the_root",
    (
        "test_read_no_write",
        _NO_WRITE,
    ): "test_no_command_the_views_answer_for_changes_a_file_but_the_named_caches",
    (
        "test_help_everywhere",
        "test_help_works_without_a_config_and_reads_like_click",
    ): "test_help_needs_none_of_the_optional_extras",
}


def is_heavy(module: str, name: str) -> bool:
    return (module, name) in HEAVY or (module, name.partition("[")[0]) in COVERED_AT_ONCE


def pytest_collection_modifyitems(items):
    for item in items:
        if is_heavy(item.module.__name__.rpartition(".")[2], item.name):
            item.add_marker(pytest.mark.heavy)
