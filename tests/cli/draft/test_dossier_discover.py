import json
import shutil

import pytest

from chitragupta.cli.draft import _dossier_reads
from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import config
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
    ):
        assert f"{prefix} {tail}" in lines


def test_cli_text_says_when_cut(project, capsys):  # noqa: F811
    _, cut = _run(capsys, "--paper", SYNC, "--limit", "1")
    assert "showing first 1; raise --limit to see more" in cut
    _, whole = _run(capsys, "--paper", SYNC)
    assert "showing first" not in whole


def test_text_is_rendered_from_its_document(project, capsys):  # noqa: F811
    document = assert_same_dict("draft dossier discover", ["--paper", SYNC], capsys)
    assert document["view"] == "paper"
