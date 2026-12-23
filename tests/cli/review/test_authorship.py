import json

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import authorship as authorship_cli
from chitragupta.core import review
from chitragupta.core.draft.authorship import Claim, Run, declare, finish, person_step, start
from tests.cli._same_dict import assert_same_dict
from tests.core.draft.authorship.helpers import make_draft, write


def _history():
    draft = make_draft("mine\n")
    start(draft, Run("codex", "s1"))
    write(draft, "mine alpha beta gamma\n")
    finish(draft, Run("codex", "s1", skill="survey-writer"))
    return draft


def test_the_aid_is_in_both_tables():
    assert "authorship" in review.AIDS
    assert "authorship" in review_main.AIDS


def test_text_shows_both_rows(isolated_config, capsys):
    draft = _history()

    assert authorship_cli.main([str(draft)]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("Authorship for ")
    assert lines[2].split() == ["person", "1", "0", "0", "0", "1", "1", "25%"]
    assert lines[3].split() == ["agents", "3", "0", "0", "0", "3", "3", "75%"]
    assert lines[4].startswith("Units written and kept")


def test_text_puts_the_declared_line_under_the_table(isolated_config, capsys):
    draft = make_draft("one two\n")
    person_step(draft)
    write(draft, "one two three\n")
    declare(draft, Claim("ben", unrecorded=True))

    assert authorship_cli.main([str(draft)]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[5] == "Declared, not recorded: 1 of ben's units."
    assert lines[6].startswith("Units written and kept")


def test_text_says_when_a_run_is_open(isolated_config, capsys):
    draft = _history()
    start(draft, Run("codex", "s1"))
    write(draft, "mine alpha beta gamma delta\n")

    assert authorship_cli.main([str(draft)]) == 0

    assert "An agent run is open" in capsys.readouterr().err


def test_json_matches_text(isolated_config, capsys):
    document = assert_same_dict("review authorship", [str(_history())], capsys)

    assert document["units"] == 4


def test_write_files_the_report(isolated_config, capsys):
    argv = [str(_history()), "--write", "--formats", "md", "--json"]

    assert authorship_cli.main(argv) == 0

    assert json.loads(capsys.readouterr().out)["written"]


def test_the_dispatcher_runs_it(isolated_config, capsys):
    assert review_main.main(["authorship", str(_history())]) == 0

    assert "agents" in capsys.readouterr().out


def test_retention_is_an_unknown_verb(isolated_config, capsys):
    with pytest.raises(SystemExit) as exit_:
        review_main.main(["retention", str(_history())])

    assert exit_.value.code == 2
