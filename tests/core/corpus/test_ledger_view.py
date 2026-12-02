import sqlite3

import pytest

from chitragupta.core import config, ledger_tables, runlock
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.ledger_view import STATUSES, build_ledger, ledger_verdict
from chitragupta.core.envelope import envelope
from chitragupta.core.refusals import UsageRefused
from tests.conftest import (
    WRITE_LOCK_HOLD,
    make_reference,
    read_under_a_held_write_lock,
)


class TestViews:
    def test_the_summary_counts_every_status_and_the_failures(self, ledger_corpus):
        assert build_ledger() == {
            **envelope("corpus ledger", "python -m chitragupta.corpus ledger --json"),
            "view": "summary",
            "ledger": str(config.LEDGER_PATH),
            "bib_file": config.BIB_FILE_PATH.name,
            "total": 5,
            "counts": {"parsed": 2, "no_pdf": 1, "discovered": 1, "parse_failed": 1},
            "failures": {"deterministic": 1, "transient": 0},
            "notes": [],
        }

    def test_an_empty_ledger_counts_zero_of_every_status(self, isolated_config, ledger_con):
        payload = build_ledger()
        assert payload["total"] == 0
        assert payload["counts"] == dict.fromkeys(STATUSES, 0)
        assert payload["failures"] == {"deterministic": 0, "transient": 0}

    def test_no_ledger_is_a_view_carrying_its_instruction(self, isolated_config):
        payload = build_ledger()
        assert payload["view"] == "no_ledger"
        assert payload["message"] == str(ledger.NoLedger())

    def test_an_item_carries_every_field_by_name(self, ledger_corpus):
        payload = build_ledger(citekey="broken_1")
        assert payload["view"] == "item"
        assert payload["row"]["citekey"] == "broken_1"
        assert payload["row"]["status"] == "parse_failed"
        assert payload["row"]["failure_kind"] == "deterministic"
        assert payload["row"]["parse_error"] == "cannot read"

    def test_an_unknown_citekey_is_an_item_with_no_row(self, ledger_corpus):
        assert build_ledger(citekey="nope_2024") == {
            **envelope(
                "corpus ledger", "python -m chitragupta.corpus ledger --citekey nope_2024 --json"
            ),
            "view": "item",
            "citekey": "nope_2024",
            "row": None,
            "notes": [],
        }

    def test_a_list_is_in_citekey_order(self, ledger_corpus):
        payload = build_ledger(list_all=True)
        assert [row["citekey"] for row in payload["rows"]] == [
            "broken_1",
            "key_0",
            "key_1",
            "key_2",
            "key_3",
        ]
        assert payload["status"] is None
        assert payload["collection"] is None

    def test_a_status_filter_keeps_only_that_status(self, ledger_corpus):
        payload = build_ledger(status="parsed")
        assert [row["citekey"] for row in payload["rows"]] == ["key_0", "key_1"]
        assert payload["status"] == "parsed"

    def test_collections_carry_the_listing_lines(self, ledger_corpus):
        payload = build_ledger(collections=True)
        assert payload["view"] == "collections"
        assert payload["lines"][0] == "No collections recorded."

    def test_each_row_carries_its_title(self, ledger_corpus):
        payload = build_ledger(list_all=True)
        assert {row["title"] for row in payload["rows"]} == {"An Example Paper"}
        assert list(payload["rows"][0])[:2] == ["citekey", "title"]
        assert build_ledger(citekey="key_0")["row"]["title"] == "An Example Paper"

    def test_a_null_title_is_none(self, ledger_corpus, ledger_con):
        ledger_con.execute("UPDATE items SET title = NULL WHERE citekey = 'key_0'")
        ledger_con.commit()
        assert build_ledger(citekey="key_0")["row"]["title"] is None

    def test_no_collections_recorded_is_an_empty_list(self, ledger_corpus):
        assert build_ledger(collections=True)["collections"] == []

    def test_collections_carry_each_entry_as_data(self, collection_corpus, ledger_con):
        ledger_tables.replace_collection_names(
            ledger_con,
            {
                "digital-twins": "Digital Twins",
                "digital-twins.modelling": "Modelling",
                "digital-twins.empty": "Nothing Yet",
            },
        )
        ledger_con.commit()
        payload = build_ledger(collections=True)
        assert payload["collections"] == [
            {"slug": "digital-twins", "display": "Digital Twins", "papers": 1},
            {"slug": "digital-twins.empty", "display": "Digital Twins / Nothing Yet", "papers": 0},
            {
                "slug": "digital-twins.modelling",
                "display": "Digital Twins / Modelling",
                "papers": 1,
            },
            {"slug": "reading-list", "display": "reading-list", "papers": 1},
        ]
        assert payload["lines"][-1] == "  4 collection(s)."

    def test_collections_win_over_every_other_flag(self, ledger_corpus):
        assert build_ledger(collections=True, citekey="key_0")["view"] == "collections"

    def test_a_citekey_wins_over_a_list(self, ledger_corpus):
        assert build_ledger(citekey="key_0", list_all=True)["view"] == "item"


class TestVerdict:
    @pytest.mark.parametrize(
        "payload, code",
        [
            ({"view": "item", "citekey": "nope_2024", "row": None}, 1),
            ({"view": "item", "citekey": "key_0", "row": {"citekey": "key_0"}}, 0),
            ({"view": "items", "status": None, "collection": None, "rows": []}, 0),
            ({"view": "no_ledger", "message": "x"}, 0),
        ],
        ids=["unknown-item", "item", "empty-list", "no-ledger"],
    )
    def test_only_an_unknown_citekey_exits_1(self, payload, code):
        assert ledger_verdict(payload) == code


class TestRefusals:
    def test_an_unknown_collection_is_a_usage_refusal(self, ledger_corpus):
        with pytest.raises(UsageRefused, match="no collection 'nonexistent'") as caught:
            build_ledger(collection="nonexistent")
        assert caught.value.exit_code == 2

    def test_an_unknown_collection_is_refused_even_when_no_row_matches(self, ledger_corpus):
        with pytest.raises(UsageRefused):
            build_ledger(status="discovered_typo", collection="nonexistent")

    def test_an_unreadable_ledger_exits_3(self, isolated_config):
        config.LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.LEDGER_PATH.write_bytes(b"not a database" * 100)
        with pytest.raises(ledger.UnreadableLedger) as caught:
            build_ledger()
        assert caught.value.exit_code == ledger.EXIT_UNREADABLE

    def test_damage_found_mid_read_exits_3(self, ledger_corpus, monkeypatch):
        def damaged(_con):
            raise sqlite3.DatabaseError("database disk image is malformed")

        monkeypatch.setattr(ledger, "failure_counts", damaged)
        with pytest.raises(ledger.UnreadableLedger) as caught:
            build_ledger()
        assert caught.value.exit_code == ledger.EXIT_UNREADABLE


class TestStdlibOnly:
    def test_it_takes_no_lock_so_it_works_during_a_sync(self, isolated_config, tmp_path):
        with runlock.pipeline_lock(isolated_config.PIPELINE_LOCK_PATH):
            assert build_ledger()["view"] == "no_ledger"


class TestReadOnly:
    def test_it_does_not_write_to_the_ledger(self, ledger_corpus):
        before = config.LEDGER_PATH.stat().st_mtime_ns
        build_ledger()
        assert config.LEDGER_PATH.stat().st_mtime_ns == before

    def test_it_waits_out_a_writers_commit_window(self, ledger_corpus):
        payload, waited = read_under_a_held_write_lock(build_ledger)

        assert payload["total"] == 5
        assert waited >= WRITE_LOCK_HOLD / 2

    def test_a_pre_failure_kind_ledger_still_summarises(
        self, isolated_config, ledger_con, tmp_path
    ):
        pdf = tmp_path / "a.pdf"
        pdf.write_bytes(b"%PDF")
        ledger.upsert_reference(ledger_con, make_reference(pdf_path=str(pdf)))
        ledger_con.execute("ALTER TABLE items RENAME COLUMN failure_kind TO fk_old")
        ledger_con.commit()

        payload = build_ledger()
        assert payload["counts"]["discovered"] == 1
        assert payload["failures"] == {"deterministic": 0, "transient": 0}
        assert build_ledger(list_all=True)["rows"][0]["failure_kind"] is None
