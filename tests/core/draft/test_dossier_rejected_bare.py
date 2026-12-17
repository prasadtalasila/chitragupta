from chitragupta.core.draft.dossier._citekeys import (
    COVERAGE_MARK,
    rejected_cell_citekeys,
    rejected_reasons,
    rejected_row_lines,
    rejected_rows,
)

ROWS = (
    "| citekey | query that surfaced it | why rejected |\n|---|---|---|\n"
    "| sample_dt_sync_2023, sample_ml_anomaly_2023 (dup) | q one | general |\n"
    "| sample_std_interop_2021 (Builder round) | q two | off-topic |\n"
    "| `sample_dt_factory_2022` | q three | kept elsewhere |\n"
    "| not_in_ledger_key | q four | gone |\n"
)
KNOWN = {
    "sample_dt_sync_2023",
    "sample_ml_anomaly_2023",
    "sample_std_interop_2021",
    "sample_dt_factory_2022",
}


def test_bare_comma_listed_and_annotated_keys_are_read_with_known(tmp_path):
    (tmp_path / "rejected.md").write_text(ROWS)
    keys = [key for _, key, _, _ in rejected_row_lines(tmp_path, KNOWN)]
    assert keys == [
        "sample_dt_sync_2023",
        "sample_ml_anomaly_2023",
        "sample_std_interop_2021",
        "sample_dt_factory_2022",
    ]


def test_without_known_only_delimited_keys_are_read(tmp_path):
    (tmp_path / "rejected.md").write_text(ROWS)
    assert [key for _, key, _, _ in rejected_row_lines(tmp_path)] == ["sample_dt_factory_2022"]


def test_rows_and_reasons_take_known(tmp_path):
    (tmp_path / "rejected.md").write_text(ROWS)
    assert rejected_rows(tmp_path, KNOWN)[2] == ("sample_std_interop_2021", "q two", "off-topic")
    assert rejected_reasons(tmp_path, KNOWN)["sample_ml_anomaly_2023"] == "general"


def test_cell_keeps_order_and_drops_repeats():
    cell = "`sample_dt_sync_2023`, sample_dt_sync_2023, sample_dt_overview_2024 (dup)"
    assert rejected_cell_citekeys(cell, KNOWN | {"sample_dt_overview_2024"}) == [
        "sample_dt_sync_2023",
        "sample_dt_overview_2024",
    ]


def test_cell_ignores_prose_words_and_unknown_tokens():
    assert rejected_cell_citekeys("general, sample_dt_sync_2023x", KNOWN) == []


def test_cell_without_known_reads_only_delimited():
    assert rejected_cell_citekeys("sample_dt_sync_2023, @sample_ml_anomaly_2023", None) == [
        "sample_ml_anomaly_2023"
    ]


def test_cell_reads_slash_separated_keys():
    cell = "sample_dt_sync_2023 / sample_dt_factory_2022 (Builder round)"
    assert rejected_cell_citekeys(cell, KNOWN) == ["sample_dt_sync_2023", "sample_dt_factory_2022"]


def test_the_coverage_marker_never_reaches_a_reason(tmp_path):
    (tmp_path / "rejected.md").write_text(
        "| `sample_dt_sync_2023` | q | rejected from coverage card, no reason given "
        f"{COVERAGE_MARK} |\n"
    )
    assert rejected_reasons(tmp_path) == {
        "sample_dt_sync_2023": "rejected from coverage card, no reason given"
    }


def test_row_lines_carry_no_marker(tmp_path):
    (tmp_path / "rejected.md").write_text(
        f"| `sample_dt_sync_2023` | q | off topic {COVERAGE_MARK} |\n"
    )
    assert rejected_row_lines(tmp_path) == [(1, "sample_dt_sync_2023", "q", "off topic")]


def test_dropping_a_bare_key_leaves_its_suffixed_twin():
    from chitragupta.core.draft.dossier._rejected_rows import drop_rejected

    rows = "| sample_dt_sync_2023-1 | q | dup |\n| sample_dt_sync_2023.v2 | q | v2 |\n"
    known = KNOWN | {"sample_dt_sync_2023-1", "sample_dt_sync_2023.v2"}
    assert drop_rejected(rows, "sample_dt_sync_2023", known=known) == rows


def test_dropping_a_bare_key_keeps_the_others_in_its_row():
    from chitragupta.core.draft.dossier._rejected_rows import drop_rejected

    assert drop_rejected(ROWS, "sample_ml_anomaly_2023", known=KNOWN).splitlines()[2] == (
        "| sample_dt_sync_2023 | q one | general |"
    )


def test_a_pipe_in_the_query_or_the_reason_is_read_unescaped(tmp_path):
    (tmp_path / "rejected.md").write_text("| `sample_dt_sync_2023` | a \\| b | c \\| d |\n")
    assert rejected_rows(tmp_path) == [("sample_dt_sync_2023", "a | b", "c | d")]


def test_a_key_named_only_in_an_annotation_is_rejected_too():
    cell = "sample_dt_sync_2023 (dup of sample_dt_overview_2024)"
    assert rejected_cell_citekeys(cell, KNOWN | {"sample_dt_overview_2024"}) == [
        "sample_dt_sync_2023",
        "sample_dt_overview_2024",
    ]
