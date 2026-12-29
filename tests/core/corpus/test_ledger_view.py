import sqlite3

import pytest

from chitragupta.core import config, ledger_citable, ledger_tables, runlock
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.ledger_view import STATUSES, build_ledger, ledger_verdict
from chitragupta.core.envelope import envelope
from chitragupta.core.refusals import UsageRefused
from tests.conftest import make_reference
from tests.kits.corpus import read_under_a_held_write_lock, WRITE_LOCK_HOLD


class TestViews:
    def test_the_summary_counts_every_status_and_the_failures(self, ledger_corpus):
        payload = build_ledger()
        assert payload == {
            **envelope("corpus ledger", "python -m chitragupta.corpus ledger --json"),
            "view": "summary",
            "ledger": str(config.LEDGER_PATH),
            "bib_file": config.BIB_FILE_PATH.name,
            "total": 5,
            "counts": {"parsed": 2, "no_pdf": 1, "discovered": 1, "parse_failed": 1},
            "failures": {"deterministic": 1, "transient": 0},
            "last_synced": payload["last_synced"],
            "notes": [],
        }
        assert payload["last_synced"] is not None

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
        ledger_con.execute("UPDATE items SET status = 'discovered' WHERE citekey = 'in_other_2024'")
        ledger_con.commit()
        payload = build_ledger(collections=True)
        assert payload["collections"] == [
            {"slug": "digital-twins", "display": "Digital Twins", "papers": 1, "parsed": 1},
            {
                "slug": "digital-twins.empty",
                "display": "Digital Twins / Nothing Yet",
                "papers": 0,
                "parsed": 0,
            },
            {
                "slug": "digital-twins.modelling",
                "display": "Digital Twins / Modelling",
                "papers": 1,
                "parsed": 1,
            },
            {"slug": "reading-list", "display": "reading-list", "papers": 1, "parsed": 0},
        ]
        assert payload["lines"][-1] == "  4 collection(s)."

    def test_collections_win_over_every_other_flag(self, ledger_corpus):
        assert build_ledger(collections=True, citekey="key_0")["view"] == "collections"

    def test_a_citekey_wins_over_a_list(self, ledger_corpus):
        assert build_ledger(citekey="key_0", list_all=True)["view"] == "item"


class TestCitable:
    def test_a_row_is_citable_only_when_parsed_and_still_in_the_bib(
        self, ledger_corpus, ledger_con
    ):
        ledger_tables.replace_stale(ledger_con, {"key_1", "key_2"})
        ledger_con.commit()
        rows = build_ledger(list_all=True)["rows"]
        assert {row["citekey"]: row["citable"] for row in rows} == {
            "broken_1": False,
            "key_0": True,
            "key_1": False,
            "key_2": False,
            "key_3": False,
        }
        assert {r["citekey"] for r in rows if r["citable"]} == ledger_citable.citable_citekeys(
            ledger_con
        )

    def test_an_item_and_a_search_say_it_too(self, ledger_corpus):
        assert build_ledger(citekey="key_0")["row"]["citable"] is True
        assert build_ledger(citekey="broken_1")["row"]["citable"] is False
        found = build_ledger(find="key", grouped=True)
        assert {row["citekey"]: row["citable"] for row in found["citekeys"]}["key_0"] is True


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


OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"


@pytest.fixture
def authored(isolated_config, ledger_con):
    for citekey, title, author, year in (
        (OVERVIEW, "Digital Twins: Definitions", "Author, A. and Builder, B.", "2024"),
        (SYNC, "State Synchronisation Strategies", "Chen, C. and\n  Eriksen, E.", "2023"),
        (FACTORY, "A Digital Twin on the Factory Floor", "Eriksen, E. and others", "2022"),
    ):
        ref = make_reference(citekey=citekey, title=title, year=year, fields={"author": author})
        ledger.upsert_reference(ledger_con, ref)
    ledger_con.commit()
    return ledger_con


class TestAuthorsAndLastSync:
    def test_each_row_carries_its_authors_given_name_first(self, authored):
        rows = {row["citekey"]: row["authors"] for row in build_ledger(list_all=True)["rows"]}
        assert rows == {
            OVERVIEW: ["A. Author", "B. Builder"],
            SYNC: ["C. Chen", "E. Eriksen"],
            FACTORY: ["E. Eriksen"],
        }
        assert list(build_ledger(citekey=SYNC)["row"])[:3] == ["citekey", "title", "authors"]

    def test_no_bib_fields_is_no_authors(self, ledger_corpus):
        assert {tuple(row["authors"]) for row in build_ledger(list_all=True)["rows"]} == {()}

    def test_the_last_sync_is_the_latest_rows(self, authored):
        authored.execute("UPDATE items SET last_synced = '2026-01-02T03:04:05Z'")
        authored.execute(
            f"UPDATE items SET last_synced = '2026-02-01T00:00:00Z' WHERE citekey = '{SYNC}'"
        )
        authored.commit()
        assert build_ledger()["last_synced"] == "2026-02-01T00:00:00Z"

    def test_an_empty_ledger_was_never_synced(self, isolated_config, ledger_con):
        assert build_ledger()["last_synced"] is None


def _keys(payload):
    return [row["citekey"] for row in payload["rows"]]


class TestFind:
    def test_find_lists_the_matching_rows_ranked(self, authored):
        payload = build_ledger(find="digital twin")
        assert payload["view"] == "items"
        assert _keys(payload) == [FACTORY, OVERVIEW]
        assert (payload["find"], payload["field"], payload["sort"], payload["desc"]) == (
            "digital twin",
            "all",
            "match",
            False,
        )
        assert payload["command"] == (
            "python -m chitragupta.corpus ledger --find 'digital twin' --json"
        )

    @pytest.mark.parametrize(
        "text, field, found",
        [
            ("sync", "citekey", [SYNC]),
            ("eriksen", "author", [FACTORY, SYNC]),
            ("floor", "title", [FACTORY]),
            ("chen strategies", "all", [SYNC]),
        ],
    )
    def test_find_reads_the_chosen_field(self, authored, text, field, found):
        assert _keys(build_ledger(find=text, field=field)) == found

    def test_find_combines_with_the_status_filter(self, authored, ledger_con):
        ledger_con.execute(f"UPDATE items SET status = 'parsed' WHERE citekey = '{FACTORY}'")
        ledger_con.commit()
        assert _keys(build_ledger(find="eriksen", status="parsed")) == [FACTORY]

    def test_an_author_lists_their_papers(self, authored):
        payload = build_ledger(author="E. Eriksen")
        assert (_keys(payload), payload["author"]) == ([FACTORY, SYNC], "E. Eriksen")
        assert payload["command"] == (
            "python -m chitragupta.corpus ledger --author 'E. Eriksen' --json"
        )

    def test_a_sort_alone_lists_every_row_in_that_order(self, authored):
        assert _keys(build_ledger(sort="year")) == [FACTORY, SYNC, OVERVIEW]
        payload = build_ledger(sort="year", desc=True)
        assert _keys(payload) == [OVERVIEW, SYNC, FACTORY]
        assert payload["command"] == (
            "python -m chitragupta.corpus ledger --sort year --desc --json"
        )

    def test_a_plain_list_keeps_citekey_order_and_says_so(self, authored):
        payload = build_ledger(list_all=True)
        assert _keys(payload) == [FACTORY, OVERVIEW, SYNC]
        assert (payload["find"], payload["author"], payload["sort"]) == (None, None, "citekey")


class TestGrouped:
    def test_grouped_is_the_found_view(self, authored):
        payload = build_ledger(find="eriksen", grouped=True, limit=1)
        assert payload["view"] == "found"
        assert (payload["find"], payload["limit"]) == ("eriksen", 1)
        assert payload["authors"] == [{"name": "E. Eriksen", "papers": 2}]
        assert (payload["citekeys"], payload["titles"]) == ([], [])
        assert payload["counts"] == {"citekeys": 0, "authors": 1, "titles": 0}
        assert payload["command"] == (
            "python -m chitragupta.corpus ledger --find eriksen --grouped --limit 1 --json"
        )

    def test_the_groups_hold_rows(self, authored):
        payload = build_ledger(find="sample_dt_s", grouped=True)
        assert [row["citekey"] for row in payload["citekeys"]] == [SYNC]
        assert payload["limit"] == 5

    def test_grouped_keeps_to_the_author(self, authored):
        payload = build_ledger(find="twin", author="Nobody Here", grouped=True)
        assert payload["counts"] == {"citekeys": 0, "authors": 0, "titles": 0}
        payload = build_ledger(find="twin", author="A. Author", grouped=True)
        assert [row["citekey"] for row in payload["titles"]] == [OVERVIEW]
        assert payload["command"] == (
            "python -m chitragupta.corpus ledger --find twin --author 'A. Author' --grouped --json"
        )

    @pytest.mark.parametrize(
        "options",
        [{"sort": "year"}, {"desc": True}],
    )
    def test_grouped_refuses_an_order_it_cannot_honour(self, authored, options):
        with pytest.raises(UsageRefused, match="--grouped"):
            build_ledger(find="twin", grouped=True, **options)

    def test_grouped_needs_find(self, authored):
        with pytest.raises(UsageRefused, match="--grouped needs --find"):
            build_ledger(grouped=True)

    def test_a_limit_below_one_is_refused(self, authored):
        with pytest.raises(UsageRefused, match="--limit"):
            build_ledger(find="x", grouped=True, limit=0)

    @pytest.mark.parametrize(
        "options",
        [{"field": "nowhere"}, {"sort": "nowhere"}],
    )
    def test_an_unknown_field_or_sort_is_refused(self, authored, options):
        with pytest.raises(UsageRefused):
            build_ledger(find="x", **options)
