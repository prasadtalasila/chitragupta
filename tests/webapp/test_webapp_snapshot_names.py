import json

import pytest

from chitragupta.cli import main as front
from chitragupta.core.draft import snapshots
from chitragupta.core.draft.dossier._versions import take
from chitragupta.webapp._routes import _authored
from tests.webapp.authored import HEADERS, SURVEY, confirmed
from tests.webapp.test_webapp_authored_writing import _authored_routes

STORED = "webapp-15-20261214-102100-0b2c"
TAKE_A_SNAPSHOT = {
    "/api/draft/dossier/apply-renames": "apply-renames",
    "/api/draft/dossier/prune/apply": "prune",
    "/api/draft/references": "references",
    "/api/draft/dossier/restore/force": "restore",
    "/api/draft/dossier/style/from": "style-from",
}


def _names():
    return {path: _authored.kind_of(route) for path, route in _authored_routes().items()}


def test_each_route_that_takes_a_snapshot_names_it_by_its_command():
    taking = {p for p, r in _authored_routes().items() if r.snapshot is not _authored._none}
    assert {path: _names()[path] for path in taking} == TAKE_A_SNAPSHOT


@pytest.mark.parametrize(
    "path, name",
    [
        ("/api/draft/dossier/init/draft", "init-title"),
        ("/api/draft/spec/seed", "spec-seed"),
        ("/api/review/agenda/unaccept", "agenda-unaccept"),
        ("/api/figure/sync/write", "figure-sync"),
        ("/api/draft/retrieve/evidence/log", "retrieve-evidence-log"),
    ],
)
def test_a_name_is_the_command_without_its_layer_and_with_the_flag_that_picks_the_mode(path, name):
    assert _names()[path] == name


def test_two_commands_never_share_a_name_and_none_takes_bind_or_edit():
    rows_of = {}
    for path, route in _authored_routes().items():
        rows_of.setdefault(_names()[path], set()).add(route.row)
    assert {name for name, rows in rows_of.items() if len(rows) > 1} == set()
    assert rows_of.keys().isdisjoint({"bind", "edit"})


def test_every_name_is_its_own_slug_and_no_number():
    for name in _names().values():
        assert snapshots.label_slug(name) == name and not name.isdigit()


@pytest.fixture
def stored(project):
    draft = project / SURVEY
    held = draft.read_bytes()
    take(draft, trigger=snapshots.MANUAL, label=STORED, with_dossier=True, records=False)
    draft.write_text("# Rewritten since\n", encoding="utf-8")
    return held


def _printed(capsys, *argv):
    assert front.main([*argv, "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def test_a_stored_snapshot_named_by_a_row_number_still_works_in_a_terminal(project, stored, capsys):
    (entry,) = _printed(capsys, "draft", "dossier", "versions", SURVEY)["dossier_versions"]
    assert (entry["label"], entry["taken_by"]) == (STORED, "webapp-15")
    shown = _printed(capsys, "draft", "dossier", "rollback", SURVEY, STORED)
    assert shown["snapshot"] == f"001-{STORED}" and not shown["performed"]
    assert SURVEY.removeprefix("content/drafts/") in " ".join(shown["restore"])
    changed = _printed(capsys, "draft", "diff", SURVEY, "--against", STORED)
    assert STORED in json.dumps(changed) and changed["words_changed"] > 0
    assert _printed(capsys, "draft", "dossier", "rollback", SURVEY, STORED, "--force")["performed"]
    assert (project / SURVEY).read_bytes() == stored


def test_a_stored_snapshot_named_by_a_row_number_still_works_in_the_webapp(project, stored, client):
    listed = client.get("/api/draft/dossier/versions", params={"draft": SURVEY}, headers=HEADERS)
    (entry,) = listed.json()["dossier_versions"]
    assert (entry["label"], entry["taken_by"]) == (STORED, "webapp-15")
    body = {"draft": SURVEY, "against": STORED}
    changed = client.post("/api/draft/diff", json=body, headers=HEADERS)
    assert changed.status_code == 200 and STORED in changed.text
    body = {"draft": SURVEY, "version": STORED}
    rolled = confirmed(client, "/api/draft/dossier/rollback/force", body)
    assert rolled.status_code == 200, rolled.text
    assert (project / SURVEY).read_bytes() == stored
