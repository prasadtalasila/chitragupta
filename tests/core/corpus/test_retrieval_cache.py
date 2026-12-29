import threading
import time

import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import retrieval
from chitragupta.core.corpus.retrieval import cache as retrieval_cache

from tests.conftest import add_citable


@pytest.fixture
def rows(ledger_con):
    add_citable(ledger_con, "a2024", title="A Digital Twin Of A Greenhouse")
    add_citable(ledger_con, "b2024", title="Structural Health Monitoring")
    retrieval_cache._forget_cache()
    return ledger.all_items(ledger_con)


def counting(calls: list[str]):
    def tokenize_item(row):
        calls.append(row["citekey"])
        return retrieval._tokenize_item(row)

    return tokenize_item


def test_it_never_saves_the_cache(rows, monkeypatch):
    monkeypatch.setattr(retrieval_cache, "_save_cache", lambda *_: pytest.fail("saved"))
    index = retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
    assert set(index) == {"a2024", "b2024"}
    assert index["b2024"]["term_freqs"]["structural"] == 1


def test_a_sound_cached_entry_is_reused(rows, monkeypatch):
    entry = {
        "fingerprint": retrieval_cache._fingerprint(rows[0]),
        "length": 1,
        "term_freqs": {"cached": 1},
    }
    monkeypatch.setattr(retrieval_cache, "_load_cache", lambda: {rows[0]["citekey"]: entry})
    calls: list[str] = []
    index = retrieval_cache.read_only_index(rows, counting(calls))
    assert index[rows[0]["citekey"]] is entry
    assert calls == [rows[1]["citekey"]]


def test_a_malformed_cached_entry_is_retokenized(rows, monkeypatch):
    entry = {"fingerprint": retrieval_cache._fingerprint(rows[0]), "length": 1, "term_freqs": []}
    monkeypatch.setattr(retrieval_cache, "_load_cache", lambda: {rows[0]["citekey"]: entry})
    calls: list[str] = []
    index = retrieval_cache.read_only_index(rows, counting(calls))
    assert isinstance(index[rows[0]["citekey"]]["term_freqs"], dict)
    assert sorted(calls) == ["a2024", "b2024"]


def test_the_saving_load_returns_its_missing_parsed_count(rows):
    index, missing = retrieval_cache._load_index(rows, retrieval._tokenize_item)
    assert set(index) == {"a2024", "b2024"}
    assert missing == 2
    assert retrieval_cache._load_index(rows[:1], retrieval._tokenize_item)[1] == 1


def test_unchanged_rows_are_not_tokenized_twice(rows):
    calls: list[str] = []
    tokenize_item = counting(calls)
    first = retrieval_cache.read_only_index(rows, tokenize_item)
    second = retrieval_cache.read_only_index(rows, tokenize_item)
    assert second is first
    assert sorted(calls) == ["a2024", "b2024"]


def test_the_same_rows_in_another_order_are_not_tokenized_again(rows):
    calls: list[str] = []
    tokenize_item = counting(calls)
    first = retrieval_cache.read_only_index(rows, tokenize_item)
    assert retrieval_cache.read_only_index(list(reversed(rows)), tokenize_item) is first
    assert sorted(calls) == ["a2024", "b2024"]


def test_changed_rows_are_rebuilt(rows, ledger_con):
    calls: list[str] = []
    tokenize_item = counting(calls)
    retrieval_cache.read_only_index(rows, tokenize_item)
    add_citable(ledger_con, "c2024", title="Another Paper")
    index = retrieval_cache.read_only_index(ledger.all_items(ledger_con), tokenize_item)
    assert set(index) == {"a2024", "b2024", "c2024"}


def test_the_memo_is_one_value_holding_the_key_and_its_index(rows):
    index = retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
    key, memoised = retrieval_cache._READ_ONLY_MEMO
    assert memoised is index
    assert {citekey for citekey, _ in key[1]} == set(index)


def test_a_reader_never_sees_one_rows_key_with_anothers_index(rows):
    done = threading.Event()
    mixed = []

    def watch():
        while not done.is_set():
            memo = retrieval_cache._READ_ONLY_MEMO
            if memo is not None and {key for key, _ in memo[0][1]} != set(memo[1]):
                mixed.append(memo)
            time.sleep(0)

    watcher = threading.Thread(target=watch)
    watcher.start()
    try:
        for turn in range(60):
            chosen = rows if turn % 2 else rows[:1]
            retrieval_cache.read_only_index(chosen, retrieval._tokenize_item)
    finally:
        done.set()
        watcher.join()
    assert mixed == []


def stats_counted(monkeypatch) -> list:
    seen = []
    real = retrieval_cache._stat_of

    def counted(parsed_path):
        seen.append(parsed_path)
        return real(parsed_path)

    monkeypatch.setattr(retrieval_cache, "_stat_of", counted)
    return seen


def test_each_parsed_file_is_stated_once_while_stats_are_held(rows, monkeypatch):
    seen = stats_counted(monkeypatch)
    with retrieval_cache.held_stats():
        for _ in range(3):
            retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
    assert sorted(seen) == sorted(row["parsed_path"] for row in rows)


def test_a_nested_hold_reuses_the_outer_one_and_nothing_outlives_it(rows, monkeypatch):
    seen = stats_counted(monkeypatch)
    with retrieval_cache.held_stats():
        retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
        with retrieval_cache.held_stats():
            retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
        retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
    assert len(seen) == len(rows)
    retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
    retrieval_cache.read_only_index(rows, retrieval._tokenize_item)
    assert len(seen) == 3 * len(rows)


def test_a_file_written_after_a_hold_is_seen_by_the_next_read(rows):
    with retrieval_cache.held_stats():
        before = retrieval_cache._fingerprint(rows[0])
    parsed = retrieval_cache.ledger_paths.parsed_file(rows[0]["parsed_path"])
    parsed.parent.mkdir(parents=True, exist_ok=True)
    parsed.write_text("greenhouse words", encoding="utf-8")
    assert retrieval_cache._fingerprint(rows[0]) != before
