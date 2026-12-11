import sqlite3

import pytest

from chitragupta.core.draft.dossier import _discover_index, _discover_rows

SURVEY = "dt-overview/survey"


@pytest.fixture
def con(project):
    return _discover_index.open_index(_discover_rows.collect())


def test_search_finds_reason_text(con):
    rows = _discover_index.search(con, "staleness", 20)
    hits = [(r["kind"], r["draft"], r["citekey"]) for r in rows]
    assert ("reason", SURVEY, "sample_std_interop_2021") in hits
    assert set(rows[0].keys()) >= {"kind", "draft", "citekey", "body", "rank"}


@pytest.mark.parametrize("text", ['twin"s', "-sync", "AND", "*", ""])
def test_search_tolerates_fts_syntax(con, text):
    assert isinstance(_discover_index.search(con, text, 20), list)


def test_search_respects_limit(con):
    assert len(_discover_index.search(con, "twin", 2)) <= 2


def test_like_fallback_matches(con, monkeypatch):
    wanted = {r["citekey"] for r in _discover_index.search(con, "staleness", 20)}
    monkeypatch.setattr(_discover_index, "FTS5", False)
    got = {r["citekey"] for r in _discover_index.search(con, "staleness", 20)}
    assert got == wanted
    assert "sample_std_interop_2021" in got


def test_tables_hold_every_row(project):
    collected = _discover_rows.collect()
    con = _discover_index.open_index(collected)
    assert con.execute("SELECT COUNT(*) FROM judgements").fetchone()[0] == len(collected.judgements)
    assert con.execute("SELECT COUNT(*) FROM citations").fetchone()[0] == len(collected.citations)
    kinds = {r[0] for r in con.execute("SELECT DISTINCT kind FROM texts")}
    assert kinds <= {"claim", "relevance", "reason", "query", "passage"}
    assert "passage" in kinds


def test_index_without_fts5_still_finds(project, monkeypatch):
    monkeypatch.setattr(_discover_index, "FTS5", False)
    con = _discover_index.open_index(_discover_rows.collect())
    got = {r["citekey"] for r in _discover_index.search(con, "staleness", 20)}
    assert "sample_std_interop_2021" in got


class _NoFts:
    def execute(self, _sql):
        raise sqlite3.OperationalError("no such module: fts5")

    def close(self):
        pass


def test_fts5_probe_reports_a_missing_module(monkeypatch):
    monkeypatch.setattr(_discover_index.sqlite3, "connect", lambda _path: _NoFts())
    assert _discover_index._fts5_available() is False


def test_dossier_outside_the_dossiers_dir_is_named_by_its_folder(project, tmp_path):
    assert _discover_rows._name(tmp_path / "loose-dossier") == "loose-dossier"
