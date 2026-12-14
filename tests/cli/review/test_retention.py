import json

from chitragupta.cli import review as review_main
from chitragupta.cli.review import retention as retention_cli
from chitragupta.core import review
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_retention import _draft, _end, _start, _write


def _history():
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nalpha beta gamma delta\n")
    _end(draft)
    _write(draft, "# S\n\nalpha beta mine\n")
    return draft


def test_the_aid_is_in_both_tables():
    assert "retention" in review.AIDS
    assert "retention" in review_main.AIDS


def test_text_shows_the_table_and_the_total(isolated_config, capsys):
    draft = _history()

    assert retention_cli.main([str(draft)]) == 0

    out = capsys.readouterr().out
    assert out.splitlines()[1].split() == [
        "section",
        "run",
        "agent",
        "words",
        "kept",
        "kept",
        "%",
        "written",
        "by",
    ]
    assert out.splitlines()[2].split() == ["S", "002", "5", "3", "60%", "survey-writer"]
    assert out.splitlines()[3].split() == ["total", "5", "3", "60%"]
    assert "counts as yours" in out


def test_text_without_runs(isolated_config, capsys):
    draft = _draft(text="# S\n\nalpha\n")

    assert retention_cli.main([str(draft)]) == 0

    assert "no agent-run text to measure" in capsys.readouterr().out


def test_json_matches_text(isolated_config, capsys):
    draft = _history()

    document = assert_same_dict("review retention", [str(draft)], capsys)

    assert document["total"] == {"written": 5, "kept": 3, "percent": 60}


def test_write_files_the_report(isolated_config, capsys):
    draft = _history()

    assert retention_cli.main([str(draft), "--write", "--formats", "md", "--json"]) == 0

    assert json.loads(capsys.readouterr().out)["written"]


def test_the_dispatcher_runs_it(isolated_config, capsys):
    draft = _history()

    assert review_main.main(["retention", str(draft)]) == 0

    assert "survey-writer" in capsys.readouterr().out
