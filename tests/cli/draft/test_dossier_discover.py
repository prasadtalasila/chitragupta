import json
import shutil

import pytest

from chitragupta.cli.draft import _dossier_reads
from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft._dossier_discover import render_discover
from chitragupta.core import config
from chitragupta.core.draft.dossier._discover import build_dossier_discover
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.draft.conftest import project  # noqa: F401  pylint: disable=unused-import
from tests.core.policy.conftest import layout  # noqa: F401  pylint: disable=unused-import

SYNC = "sample_dt_sync_2023"


def _run(capsys, *argv):
    capsys.readouterr()
    code = dossier_cli.main(["discover", *argv])
    return code, capsys.readouterr().out


def test_cli_json_paper_view(project, capsys):  # noqa: F811
    code, out = _run(capsys, "--paper", SYNC, "--json")
    document = json.loads(out)
    assert code == 0
    assert document["view"] == "paper"
    assert len(document["rows"]) == 4


def test_cli_text_ends_with_gaps(project, capsys):  # noqa: F811
    _, clean = _run(capsys, "--paper", SYNC)
    assert "unparsed:" not in clean
    shutil.copytree(project / "dt-overview" / "survey", project / "dt-overview" / "orphan")
    for draft in (config.DRAFTS_DIR / "dt-overview").glob("orphan*"):
        draft.unlink()
    _, text = _run(capsys, "--paper", SYNC)
    assert text.rstrip("\n").splitlines()[-1].startswith("unparsed:")


def test_render_reads_the_payload_alone(project, tmp_path, monkeypatch):  # noqa: F811
    args = dossier_cli.build_parser().parse_args(["discover", "--paper", SYNC])
    payload = _dossier_reads.ARGS["discover"](args)
    assert_renders_from_its_payload(
        _dossier_reads.RENDERS["discover"], payload, tmp_path, monkeypatch
    )


def test_cli_blank_answers(project, capsys):  # noqa: F811
    code, out = _run(capsys, "--json")
    assert code == 0
    assert json.loads(out)["view"] == "paper"


def test_cli_verdict_and_draft(project, capsys):  # noqa: F811
    code, out = _run(capsys, "--draft", "survey", "--verdict", "rejected", "--json")
    rows = json.loads(out)["rows"]
    assert code == 0
    assert [row["citekey"] for row in rows] == ["sample_std_interop_2021"]


@pytest.mark.parametrize("flag", ["--verdict", "--group-by"])
def test_cli_bad_choice_is_argparse_error(flag, capsys):
    with pytest.raises(SystemExit) as stop:
        dossier_cli.main(["discover", flag, "maybe"])
    assert stop.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_cli_text_heads_with_filters_and_summary(project, capsys):  # noqa: F811
    _, text = _run(capsys, "--paper", SYNC)
    lines = text.splitlines()
    assert lines[0] == f"paper {SYNC}"
    assert "4 drafts · 4 kept · 0 rejected" in lines
    _, blank = _run(capsys)
    assert blank.splitlines()[0] == "all papers in all drafts"
    _, many = _run(capsys, "--verdict", "rejected", "--draft", "survey", "staleness")
    assert many.splitlines()[0] == "draft dt-overview/survey, verdict rejected, text staleness"


def test_cli_summary_counts_one_draft_in_the_singular(project, capsys):  # noqa: F811
    _, text = _run(capsys, "--paper", SYNC, "--draft", "survey")
    assert "1 draft · 1 kept · 0 rejected" in text.splitlines()


def test_cli_topics_text_has_no_draft_summary(project, capsys):  # noqa: F811
    for argv in (("--topics",), ("--group-by", "topic", "--paper", SYNC)):
        _, text = _run(capsys, *argv)
        assert " kept · " not in text


def test_policy_allows_discover_filters(layout):  # noqa: F811
    line = "python -P -m chitragupta.draft dossier discover --verdict kept --group-by draft"
    assert decide(Command(line), READ, layout).verdict == "allow"


def test_policy_allows_discover(layout):  # noqa: F811
    line = "python -P -m chitragupta.draft dossier discover --paper sample_dt_sync_2023"
    assert decide(Command(line), READ, layout).verdict == "allow"


def test_help_shows_each_example_on_its_own_line(capsys):
    with pytest.raises(SystemExit):
        dossier_cli.main(["discover", "--help"])
    lines = [line.strip() for line in capsys.readouterr().out.splitlines()]
    prefix = "$ python -m chitragupta.draft dossier discover"
    for tail in (
        '"staleness"',
        "--paper sample_dt_sync_2023",
        '--title "state synchronisation"',
        "--draft survey",
        "--contested",
        '--topic "digital twin"',
        "--topics",
        "--verdict rejected --group-by draft",
        "--paper sample_dt_sync_2023 --group-by topic",
    ):
        assert f"{prefix} {tail}" in lines


def test_cli_text_says_when_cut(project, capsys):  # noqa: F811
    _, cut = _run(capsys, "--paper", SYNC, "--limit", "1")
    assert "showing 1 of 4; raise --limit to see more" in cut
    _, whole = _run(capsys, "--paper", SYNC)
    assert "showing " not in whole


def test_text_is_rendered_from_its_document(project, capsys):  # noqa: F811
    document = assert_same_dict("draft dossier discover", ["--paper", SYNC], capsys)
    assert document["view"] == "paper"


def test_cli_text_prints_only_the_answers_gaps(project, capsys):  # noqa: F811
    shutil.copytree(project / "dt-overview" / "survey", project / "dt-overview" / "orphan")
    for draft in (config.DRAFTS_DIR / "dt-overview").glob("orphan*"):
        draft.unlink()
    _, text = _run(capsys, "--draft", "dt-overview/survey")
    assert "dt-overview/orphan draft" not in text
    assert "and 1 more gaps in other drafts" in text
    _, whole = _run(capsys, "--draft", "dt-overview/orphan")
    assert "dt-overview/orphan draft: no draft file" in whole
    assert "more gaps" not in whole
    _, raw = _run(capsys, "--draft", "dt-overview/survey", "--json")
    assert any(g["draft"] == "dt-overview/orphan" for g in json.loads(raw)["gaps"])


def test_cli_text_says_not_parsed_in_the_ledger(project, capsys):  # noqa: F811
    from chitragupta.core.corpus import ledger

    con = ledger.connect()
    con.execute("DELETE FROM items WHERE citekey = ?", (SYNC,))
    con.commit()
    con.close()
    _, text = _run(capsys, "--paper", SYNC)
    assert "(not parsed in the ledger)" in text
    assert "not in the ledger" not in text


def test_cli_topics_text_says_used(project, capsys):  # noqa: F811
    _, text = _run(capsys, "--topics")
    assert " used, " in text
    assert " kept, " not in text


def test_cli_text_prints_gaps_of_drafts_named_inside_rows(project, capsys):  # noqa: F811
    shutil.copytree(project / "dt-overview" / "survey", project / "dt-overview" / "orphan")
    for draft in (config.DRAFTS_DIR / "dt-overview").glob("orphan*"):
        draft.unlink()
    for view in (["--contested"], ["--topics"]):
        _, text = _run(capsys, *view)
        assert "dt-overview/orphan draft: no draft file" in text
        assert "more gaps" not in text


def test_cli_text_find_view(project, capsys):  # noqa: F811
    _, text = _run(capsys, "staleness")
    assert "sample_std_interop_2021  dt-overview/survey  [reason]" in text


def test_cli_text_topic_view(project, capsys):  # noqa: F811
    _, text = _run(capsys, "--topic", "digital twin")
    assert f"{SYNC}  score 0.32: kept in " in text


def test_cli_text_says_when_nothing_is_found(project, capsys):  # noqa: F811
    _, text = _run(capsys, "unmatchedword")
    assert "\nNothing found.\n" in text


def test_paper_text_skips_empty_judgements_and_missing_topics(project):  # noqa: F811
    config.TOPIC_SET_PATH.unlink()
    payload = build_dossier_discover(paper=SYNC)
    for row in payload["rows"]:
        for judged in row["judgements"]:
            judged["claim"] = judged["reason"] = ""
    text = render_discover(payload)
    assert "kept:" not in text
    assert "topics:" not in text
