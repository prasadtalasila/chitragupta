import json
import os
import time
from datetime import datetime

import pytest

from chitragupta.core import config, events
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._status_entries import AgendaItemEntry
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import report_path
from chitragupta.core.review import activity
from chitragupta.core.review.activity import build_activity


def _at(path, day):
    seconds = datetime.fromisoformat(f"{day}T12:00:00+00:00").timestamp()
    os.utime(path, (seconds, seconds))


def _draft(name, day, genre="survey", body="# T\n\n## 1. One\n\ntext\n"):
    path = config.DRAFTS_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    dossier.init(path, genre)
    _at(path, day)
    return path


def _log(draft, text):
    (dossier.dossier_dir(draft) / "revisions.md").write_text(text, encoding="utf-8")


def _report(draft, aid, day):
    path = report_path(draft, aid, "json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}", encoding="utf-8")
    _at(path, day)


def _rows(**asked):
    return build_activity(**asked)["rows"]


def _one(**asked):
    (row,) = _rows(**asked)
    return row


def test_a_logged_revision_newer_than_the_file_wins(ledger_con):
    draft = _draft("sim/digest.md", "2026-11-01")
    _log(draft, "# Revisions\n\n- 2026-11-07: cut repeats\n")
    assert _one()["last_change"] == {"date": "2026-11-07", "source": "revisions"}


def test_a_save_newer_than_the_log_wins(ledger_con):
    draft = _draft("sim/digest.md", "2026-11-20")
    _log(draft, "## 2026-11-07 -- cut repeats\n")
    assert _one()["last_change"] == {"date": "2026-11-20", "source": "file"}


@pytest.mark.parametrize("log", ["", "<!-- 2026-12-30 -->\n", "- 2026-13-40: nonsense\n"])
def test_a_log_with_no_valid_date_falls_back_to_the_file(ledger_con, log):
    draft = _draft("sim/digest.md", "2026-11-20")
    _log(draft, log)
    assert _one()["last_change"] == {"date": "2026-11-20", "source": "file"}


def test_a_missing_log_falls_back_to_the_file(ledger_con):
    draft = _draft("sim/digest.md", "2026-11-20")
    (dossier.dossier_dir(draft) / "revisions.md").unlink()
    assert _one()["last_change"]["source"] == "file"


def test_reports_are_marked_stale_against_the_draft(ledger_con):
    draft = _draft("dt/survey.md", "2026-12-03")
    _report(draft, "support", "2026-12-04")
    _report(draft, "verbatim", "2026-11-28")
    row = _one()
    assert {r["kind"]: r["stale"] for r in row["reports"]} == {"support": False, "verbatim": True}
    assert row["stale_reports"] == 1


def test_the_step_gate_and_agenda_come_from_the_steps(ledger_con):
    draft = _draft("dt/survey.md", "2026-12-03")
    agenda = report_path(draft, "agenda", "json")
    agenda.parent.mkdir(parents=True, exist_ok=True)
    item = dict.fromkeys(AgendaItemEntry.__annotations__, "x")
    agenda.write_text(
        json.dumps({"aid": "agenda", "items": [item, {**item, "id": "b"}]}), encoding="utf-8"
    )
    _at(agenda, "2026-12-01")
    row = _one()
    assert row["step"] is not None and row["step_label"]
    assert (row["gate"], row["gate_failures"], row["gate_problem"]) == ("pass", 0, None)
    assert (row["open_items"], row["agenda_stale"]) == (2, True)


def test_a_failing_gate_counts_its_unknown_citekeys_once_each(ledger_con):
    _draft(
        "dt/survey.md",
        "2026-12-03",
        body="# T\n\nSee [@ferko_architecting_2022].\n\nAgain [@ferko_architecting_2022].\n",
    )
    row = _one()
    assert (row["gate"], row["gate_failures"]) == ("fail", 1)
    assert build_activity()["summary"]["gate_failing"] == 1


def test_no_agenda_is_null_not_stale(ledger_con):
    _draft("dt/survey.md", "2026-12-03")
    assert (_one()["open_items"], _one()["agenda_stale"]) == (None, False)


def test_a_scope_with_no_genre_keeps_the_row(ledger_con):
    draft = _draft("dt/survey.md", "2026-12-03")
    scope = dossier.dossier_dir(draft) / "scope.md"
    scope.write_text(scope.read_text("utf-8").replace("- genre: survey", ""), "utf-8")
    row = _one()
    assert (row["step"], row["step_label"]) == (None, None)
    assert "no genre" in row["step_reason"]


def test_no_ledger_reports_the_gate_problem(isolated_config):
    _draft("dt/survey.md", "2026-12-03")
    row = _one()
    assert row["gate"] is None and row["gate_problem"]


def test_rows_sort_newest_first_and_undated_last(ledger_con, monkeypatch):
    _draft("a/old.md", "2026-10-01")
    _draft("b/new.md", "2026-12-01")
    undated = _draft("c/undated.md", "2026-11-01")
    real = activity._saved_day
    monkeypatch.setattr(
        activity, "_saved_day", lambda draft: None if draft.name == undated.name else real(draft)
    )
    assert [row["dossier"] for row in _rows()] == ["b/new", "a/old", "c/undated"]


def test_a_draft_gone_from_disk_has_no_save_day(tmp_path):
    assert activity._saved_day(tmp_path / "gone.md") is None


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="time.tzset is POSIX-only")
def test_the_save_day_is_the_local_day(ledger_con, monkeypatch):
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    time.tzset()
    try:
        draft = _draft("sim/digest.md", "2026-11-20")
        seconds = datetime.fromisoformat("2026-11-21T07:30:00+00:00").timestamp()
        os.utime(draft, (seconds, seconds))
        _log(draft, "- 2026-11-20: the same edit\n")
        assert _one()["last_change"] == {"date": "2026-11-20", "source": "revisions"}
    finally:
        monkeypatch.delenv("TZ")
        time.tzset()


def test_a_draft_with_every_step_done_says_so(ledger_con, monkeypatch):
    _draft("dt/survey.md", "2026-12-03")
    real = activity.steps_entry

    def finished(draft):
        entry = real(draft)
        return {**entry, "current": None}

    monkeypatch.setattr(activity, "steps_entry", finished)
    row = _one()
    assert (row["step"], row["step_label"], row["step_reason"]) == ("done", "Done", None)


def test_since_draft_and_stale_filter_and_total_counts_before_limit(ledger_con):
    _draft("a/one.md", "2026-10-01")
    two = _draft("b/two.md", "2026-11-10")
    _draft("b/three.md", "2026-12-01")
    _report(two, "support", "2026-11-01")
    payload = build_activity(since="2026-11-05", limit=1)
    assert (payload["total"], payload["truncated"], len(payload["rows"])) == (2, True, 1)
    assert payload["summary"] == {"shown": 1, "with_stale": 1, "gate_failing": 0}
    assert [row["dossier"] for row in _rows(draft="B/TW")] == ["b/two"]
    assert [row["dossier"] for row in _rows(stale=True)] == ["b/two"]
    assert build_activity(draft="")["filters"] == {
        "since": None,
        "draft": None,
        "stale": False,
    }


@pytest.mark.parametrize("asked", [{"since": "11/05/2026"}, {"since": "2026-02-30"}, {"limit": 0}])
def test_a_bad_filter_is_refused(isolated_config, asked):
    with pytest.raises(UsageRefused):
        build_activity(**asked)


def test_no_drafts_says_so(isolated_config):
    noted = []
    with events.sink(noted.append):
        payload = build_activity()
    assert payload["rows"] == [] and payload["total"] == 0
    assert any("No drafts found" in str(event) for event in noted)
