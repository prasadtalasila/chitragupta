import json
import shutil

import pytest

from chitragupta.cli import main as front
from chitragupta.core import config
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL
from tests.conftest import REPO_ROOT

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
SURVEY = "content/drafts/dt-overview/survey.md"
STORED = "webapp-15-20261214-102100-0b2c"


@pytest.fixture
def draft(ledger_con, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path.resolve())
    monkeypatch.chdir(tmp_path)
    for name in ("drafts", "dossiers"):
        shutil.copytree(SAMPLE / "content" / name, config.CONTENT_DIR / name)
    return tmp_path / SURVEY


def _printed(capsys, *argv):
    assert front.main(["draft", *argv, "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def test_a_stored_snapshot_named_by_a_row_number_lists_compares_and_rolls_back(draft, capsys):
    held = draft.read_bytes()
    take(draft, trigger=MANUAL, label=STORED, with_dossier=True, records=False)
    draft.write_text("# Rewritten since\n", encoding="utf-8")

    (entry,) = _printed(capsys, "dossier", "versions", SURVEY)["dossier_versions"]
    assert (entry["label"], entry["taken_by"]) == (STORED, "webapp-15")
    shown = _printed(capsys, "dossier", "rollback", SURVEY, STORED)
    assert (shown["snapshot"], shown["performed"]) == (f"001-{STORED}", False)
    assert any(path.endswith("dt-overview/survey.md") for path in shown["restore"])
    changed = _printed(capsys, "diff", SURVEY, "--against", STORED)
    assert STORED in json.dumps(changed) and changed["words_changed"] > 0
    assert _printed(capsys, "dossier", "rollback", SURVEY, STORED, "--force")["performed"]
    assert draft.read_bytes() == held
