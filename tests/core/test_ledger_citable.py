import sqlite3

import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core import ledger_citable, ledger_tables

from tests.conftest import add_parsed_item, make_reference


def _seed_every_status(ledger_con, tmp_path):
    add_parsed_item(ledger_con, tmp_path, "parsed_a_2024", "some text")
    ledger.upsert_reference(ledger_con, make_reference(citekey="nopdf_b_2024"))
    add_parsed_item(ledger_con, tmp_path, "failed_c_2024", "old text")
    ledger.mark_parse_failed(ledger_con, "failed_c_2024", "corrupt pdf")
    pdf = tmp_path / "found.pdf"
    pdf.write_bytes(b"%PDF-1.4 dummy")
    ledger.upsert_reference(ledger_con, make_reference(citekey="found_d_2024", pdf_path=str(pdf)))


class TestCitable:
    def test_only_a_parsed_row_is_citable(self, ledger_con, tmp_path):
        _seed_every_status(ledger_con, tmp_path)
        assert ledger_citable.citable_citekeys(ledger_con) == {"parsed_a_2024"}

    def test_every_other_row_maps_to_its_status(self, ledger_con, tmp_path):
        _seed_every_status(ledger_con, tmp_path)
        assert ledger_citable.unparsed_citekeys(ledger_con) == {
            "nopdf_b_2024": "no_pdf",
            "failed_c_2024": "parse_failed",
            "found_d_2024": "discovered",
        }

    def test_an_empty_ledger_has_nothing_either_way(self, ledger_con):
        assert ledger_citable.citable_citekeys(ledger_con) == set()
        assert ledger_citable.unparsed_citekeys(ledger_con) == {}
        assert ledger_citable.citability(ledger_con) == (set(), {})


class TestStale:
    def test_a_key_the_last_sync_found_gone_is_not_citable(self, ledger_con, tmp_path):
        _seed_every_status(ledger_con, tmp_path)
        add_parsed_item(ledger_con, tmp_path, "parsed_e_2024", "more text")
        ledger_tables.replace_stale(ledger_con, {"parsed_e_2024"})
        assert ledger_citable.citable_citekeys(ledger_con) == {"parsed_a_2024"}

    def test_stale_names_only_keys_that_still_have_a_row(self, ledger_con, tmp_path):
        _seed_every_status(ledger_con, tmp_path)
        ledger_tables.replace_stale(ledger_con, {"parsed_a_2024", "nopdf_b_2024", "pruned_f_2024"})
        reasons = ledger_citable.citability(ledger_con)[1]
        assert {key for key, why in reasons.items() if why == ledger_citable.STALE} == {
            "parsed_a_2024",
            "nopdf_b_2024",
        }

    @pytest.mark.parametrize("read", [ledger_citable.citable_citekeys, ledger_citable.citability])
    def test_a_stale_table_that_cannot_be_read_raises_and_passes_no_key(
        self, ledger_con, tmp_path, read
    ):
        _seed_every_status(ledger_con, tmp_path)
        ledger_con.execute("DROP TABLE stale_citekeys")
        with pytest.raises(sqlite3.OperationalError, match="stale_citekeys"):
            read(ledger_con)
