import sqlite3

import pytest

from chitragupta.core.draft.dossier.discover import _index, _rows

SURVEY = "dt-overview/survey"


@pytest.fixture
def con(project):
    return _index.open_index(_rows.collect())


def test_search_finds_reason_text(con):
    rows = _index.search(con, "staleness", 20)
    hits = [(r["kind"], r["draft"], r["citekey"]) for r in rows]
    assert ("reason", SURVEY, "sample_std_interop_2021") in hits
    assert set(rows[0].keys()) >= {"kind", "draft", "citekey", "body", "rank"}


@pytest.mark.parametrize("text", ['twin"s', "-sync", "AND", "*", ""])
def test_search_tolerates_fts_syntax(con, text):
    assert isinstance(_index.search(con, text, 20), list)


@pytest.mark.parametrize("fts5", [_index.FTS5, False])
def test_a_nul_separates_words_as_a_space_does(project, monkeypatch, fts5):
    monkeypatch.setattr(_index, "FTS5", fts5)
    con = _index.open_index(_rows.collect())
    wanted = [tuple(row) for row in _index.search(con, "staleness twin", 20)]
    assert wanted
    assert [tuple(row) for row in _index.search(con, "staleness\0twin", 20)] == wanted
    assert _index.search(con, "\0", 20) == []


def test_search_respects_limit(con):
    assert len(_index.search(con, "twin", 2)) <= 2


def test_like_fallback_matches(con, monkeypatch):
    wanted = {r["citekey"] for r in _index.search(con, "staleness", 20)}
    monkeypatch.setattr(_index, "FTS5", False)
    got = {r["citekey"] for r in _index.search(con, "staleness", 20)}
    assert got == wanted
    assert "sample_std_interop_2021" in got


def test_tables_hold_every_row(project):
    collected = _rows.collect()
    con = _index.open_index(collected)
    assert con.execute("SELECT COUNT(*) FROM judgements").fetchone()[0] == len(collected.judgements)
    assert con.execute("SELECT COUNT(*) FROM citations").fetchone()[0] == len(collected.citations)
    kinds = {r[0] for r in con.execute("SELECT DISTINCT kind FROM texts")}
    assert kinds <= {"claim", "relevance", "reason", "query", "passage"}
    assert "passage" in kinds


def test_index_without_fts5_still_finds(project, monkeypatch):
    monkeypatch.setattr(_index, "FTS5", False)
    con = _index.open_index(_rows.collect())
    got = {r["citekey"] for r in _index.search(con, "staleness", 20)}
    assert "sample_std_interop_2021" in got


class _NoFts:
    def execute(self, _sql):
        raise sqlite3.OperationalError("no such module: fts5")

    def close(self):
        pass


def test_fts5_probe_reports_a_missing_module(monkeypatch):
    monkeypatch.setattr(_index.sqlite3, "connect", lambda _path: _NoFts())
    assert _index._fts5_available() is False
