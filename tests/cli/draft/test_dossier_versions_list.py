import json

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._versions import AGENT_RUN, MANUAL, MARK_REVISION, RunMark, take
from tests.conftest import versioned_draft

TAKEN = "2026-12-14T10:05:00"


def _edit(draft, n):
    draft.write_text(f"# A survey\n\nversion {n}\n", encoding="utf-8")


def _history():
    draft = versioned_draft()
    dossier_dir(draft).mkdir(parents=True, exist_ok=True)
    (dossier_dir(draft) / "scope.md").write_text("scope\n", encoding="utf-8")
    take(draft, trigger=MARK_REVISION, revision_label="re-ground", with_dossier=True)
    _edit(draft, 2)
    take(
        draft, trigger=AGENT_RUN, with_dossier=True, run=RunMark(phase="end", skill="draft-reviser")
    )
    take(draft, trigger=MANUAL, label="webapp-bind-20261214-095800-a3f1", with_dossier=True)
    _edit(draft, 3)
    take(
        draft, trigger=AGENT_RUN, with_dossier=True, run=RunMark(phase="end", harness="claude-code")
    )
    take(draft, trigger=MANUAL, label="sent to supervisor", with_dossier=True)
    for path in (dossier_dir(draft) / "versions").iterdir():
        manifest = json.loads((path / "snapshot.json").read_text())
        manifest["taken_at"] = TAKEN
        (path / "snapshot.json").write_text(json.dumps(manifest))
    return draft


def test_default_hides_agent_runs_newest_first(isolated_config, capsys):
    draft = _history()

    assert dossier_cli.main(["versions", str(draft)]) == 0

    assert capsys.readouterr().out == (
        "005  2026-12-14 10:05  manual         sent to supervisor\n"
        "003  2026-12-14 10:05  webapp-bind\n"
        '001  2026-12-14 10:05  mark-revision  "re-ground"\n'
        "2 agent-run checkpoints hidden; --all shows them.\n"
    )


def test_all_lists_every_version(isolated_config, capsys):
    draft = _history()

    assert dossier_cli.main(["versions", str(draft), "--all"]) == 0

    assert capsys.readouterr().out == (
        "005  2026-12-14 10:05  manual         sent to supervisor\n"
        "004  2026-12-14 10:05  agent-run      end    webapp turn (claude-code)\n"
        "003  2026-12-14 10:05  webapp-bind\n"
        "002  2026-12-14 10:05  agent-run      end    draft-reviser\n"
        '001  2026-12-14 10:05  mark-revision  "re-ground"\n'
    )


def test_json_lists_everything_with_the_hidden_count(isolated_config, capsys):
    draft = _history()

    assert dossier_cli.main(["versions", str(draft), "--json"]) == 0

    document = json.loads(capsys.readouterr().out)
    assert document["hidden"] == 2
    assert [entry["taken_by"] for entry in document["dossier_versions"]] == [
        "mark-revision",
        "agent-run",
        "webapp-bind",
        "agent-run",
        "manual",
    ]
    assert document["dossier_versions"][1]["skill"] == "draft-reviser"


def test_no_hidden_line_without_agent_runs(isolated_config, capsys):
    draft = versioned_draft()
    take(draft, trigger=MANUAL, label="only")

    assert dossier_cli.main(["versions", str(draft)]) == 0

    assert "hidden" not in capsys.readouterr().out
