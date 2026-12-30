import json

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import activity as activity_cli
from chitragupta.cli.review.activity import render_text
from chitragupta.core import review
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_activity import _draft, _log, _report


def _payload(rows, total=None, **filters):
    return {
        "view": "activity",
        "filters": {"since": None, "draft": None, "stale": False, **filters},
        "total": len(rows) if total is None else total,
        "truncated": False,
        "summary": {
            "shown": len(rows),
            "with_stale": sum(1 for r in rows if r["stale_reports"]),
            "gate_failing": sum(1 for r in rows if r["gate"] == "fail"),
        },
        "rows": rows,
    }


def _row(**over):
    row = {
        "draft": "content/drafts/dt/survey.md",
        "dossier": "dt/survey",
        "title": "A survey",
        "genre": "survey",
        "last_change": {"date": "2026-12-03", "source": "revisions"},
        "step": "check",
        "step_label": "Check",
        "step_reason": None,
        "gate": "pass",
        "gate_failures": 0,
        "gate_problem": None,
        "open_items": 3,
        "agenda_stale": True,
        "reports": [
            {"kind": "support", "md": "x", "json": None, "modified": "m", "stale": False},
            {"kind": "verbatim", "md": "x", "json": None, "modified": "m", "stale": True},
        ],
        "stale_reports": 1,
    }
    return {**row, **over}


def test_activity_is_a_verb_not_an_aid():
    assert "activity" not in review.AIDS
    assert "activity" in review_main.VERBS


def test_the_text_is_a_table_with_a_summary_and_footer():
    plain = _row(
        dossier="sim/digest",
        last_change={"date": "2026-11-26", "source": "file"},
        step=None,
        gate="fail",
        gate_failures=8,
        open_items=None,
        agenda_stale=False,
        reports=[],
        stale_reports=0,
    )
    text = render_text(_payload([_row(), plain], since="2026-11-01", stale=True, draft="s"))
    assert text.splitlines()[0] == (
        "2 of 2 drafts changed since 2026-11-01 matching 's' with a stale review "
        "(1 with a stale review, 1 failing the gate)"
    )
    assert "3 Dec    dt/survey   check  pass    3 open (stale)  1 of 2 stale: verbatim" in text
    assert "26 Nov*  sim/digest  -      FAIL 8  -               none" in text
    assert "* date from the draft file; no newer revisions.md entry." in text


def test_current_reports_and_an_undated_row_and_no_gate():
    row = _row(
        last_change={"date": None, "source": None},
        gate=None,
        stale_reports=0,
        reports=[_row()["reports"][0]],
    )
    text = render_text(_payload([row]))
    assert "-        dt/survey  check  -     3 open (stale)  1 current" in text
    assert "* date" not in text


def test_no_rows_prints_the_summary_only():
    assert (
        render_text(_payload([])) == "0 of 0 drafts (0 with a stale review, 0 failing the gate)\n"
    )


def test_the_text_renders_from_its_payload_alone(tmp_path, monkeypatch):
    assert_renders_from_its_payload(render_text, _payload([_row()]), tmp_path, monkeypatch)


def test_the_command_prints_rows_and_json(ledger_con, capsys):
    draft = _draft("dt/survey.md", "2026-12-03")
    _log(draft, "- 2026-12-05: tidy\n")
    _report(draft, "support", "2026-11-01")
    assert review_main.main(["activity"]) == 0
    assert "dt/survey" in capsys.readouterr().out
    assert activity_cli.main(["--json", "--stale"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["rows"][0]["stale_reports"] == 1
    assert document["filters"]["stale"] is True


@pytest.mark.parametrize("argv", [["--since", "11/05/2026"], ["--limit", "0"]])
def test_a_bad_filter_exits_two(isolated_config, capsys, argv):
    assert review_main.main(["activity", *argv]) == 2
    assert capsys.readouterr().err


def test_help_lists_activity(capsys):
    with pytest.raises(SystemExit):
        review_main.main(["--help"])
    assert "activity" in capsys.readouterr().out


def test_the_text_is_the_json_document_rendered(ledger_con, capsys):
    draft = _draft("dt/survey.md", "2026-12-03")
    _report(draft, "support", "2026-11-01")
    document = assert_same_dict("review activity", [], capsys)
    assert document["verb"] == "review activity"


def test_stale_names_every_cause(capsys):
    footer = render_text(_payload([_row()])).splitlines()[-1]
    assert footer == (
        "Stale = the draft changed since, or for a reader report its card or an earlier chapter. "
        "This view changes nothing."
    )
    with pytest.raises(SystemExit):
        activity_cli.main(["--help"])
    told = capsys.readouterr().out
    assert "Only drafts with a stale review report" in told
    assert "older than the draft" not in told
