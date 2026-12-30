import dataclasses
import json

import pytest
from _parity_cases_authored import CASES, FRESH
from _parity_project import SURVEY, SYNC, VALE, run_cli
from _parity_run import BASE, cli, compare, run
from _parity_cases import Case
from _parity_cases_read import READER
from test_parity_write import _changes, _digest, _restore, files

from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import READER_JSON
from chitragupta.core.draft.dossier.archive import build_dossier_export
from chitragupta.core.draft.dossier._outline import span_digest
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from chitragupta.core.draft.dossier._stage_command import build_dossier_stage
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.core.policy import rows, scope
from chitragupta.core.review.agenda._accept import ACCEPTABLE
from chitragupta.webapp._routes import write_views
from tests.webapp.conftest import AUTH

ROUTES = {route.path: route for module in write_views.MODULES for route in module.ROUTES}
CUT = f"**Point:** A budget.\nIt is set [@{SYNC}].\n"
SKELETON = f"# Fresh\n\n## One\n\n**Point:** Kept.\nState moves [@{SYNC}].\n\n{CUT}"
SNAPSHOTS = (
    "drafts-before-restore-",
    "webapp-",
    "-before-rollback-",
    "-cli-style-fix-",
    "/authorship",
)


def _fresh(root):
    (root / FRESH).write_text("# Fresh\n\n## One\n\nSome text.\n", encoding="utf-8")
    return {}


def _export(root):
    archive = build_dossier_export(["dt-overview/survey"])["archive"]
    (root / SURVEY).write_text("# Changed since the export\n", encoding="utf-8")
    return {"{archive}": archive.rsplit("/", 1)[-1]}


def _agenda(root):
    done = run_cli(root, "review", "agenda", SURVEY, "--json", "--formats", "md")
    assert done.returncode in (0, 1), done.stderr
    items = json.loads(done.stdout)["items"]
    return {"{finding}": next(item["id"] for item in items if item["class"] in ACCEPTABLE)}


def _accepted(root):
    found = _agenda(root)
    done = run_cli(
        root, "review", "agenda", SURVEY, "--accept", found["{finding}"], "--formats", "md"
    )
    assert done.returncode == 0, done.stderr
    return found


def _held(root):
    return {"{version}": build_dossier_snapshot(SURVEY, "kept")["snapshot"]}


def _snapshot(root):
    snap = build_dossier_snapshot(SURVEY, "kept")["snapshot"]
    (root / SURVEY).write_text("# Changed since the snapshot\n", encoding="utf-8")
    return {"{version}": snap}


def _kept(changes):
    return {k: v for k, v in changes.items() if not any(mark in k for mark in SNAPSHOTS)}


def _styled(root):
    (root / FRESH).write_text("# Fresh\n\n## One\n\nThis is obviously true.\n", encoding="utf-8")
    dossier.init(root / FRESH, "survey")
    done = run_cli(root, "draft", "style", FRESH, "--json")
    assert done.returncode in (0, 1), done.stderr
    found = json.loads(done.stdout)["drafts"][0]["findings"]
    return {"{occurrence}": found[0]["occurrences"][0]["id"]} if found else {}


def _dismissed(root):
    found = _styled(root)
    if found:
        done = run_cli(root, "draft", "style", "dismiss", FRESH, found["{occurrence}"])
        assert done.returncode == 0, done.stderr
    return found


def _covered(root):
    survey = root / SURVEY
    survey.write_text(
        survey.read_text("utf-8").replace("@sample_ml_anomaly_2023", "@sample_dt_sync_2023"),
        "utf-8",
    )
    done = run_cli(root, "review", "coverage", SURVEY, "--write", "--formats", "md")
    assert done.returncode == 0, done.stderr
    return {"{candidate}": "sample_ml_anomaly_2023"}


def _card_rejected(root):
    found = _covered(root)
    done = run_cli(root, "review", "coverage", SURVEY, "--reject", found["{candidate}"])
    assert done.returncode == 0, done.stderr
    return found


def _titled(root):
    (root / FRESH).write_text("# Fresh\n", encoding="utf-8")
    return {}


def _skeleton(root):
    draft = root / FRESH
    draft.write_text(SKELETON, encoding="utf-8")
    dossier.init(draft, "survey")
    evidence = dossier.dossier_dir(draft) / "evidence.md"
    evidence.write_text(f"## `{SYNC}`\n\nclaim: x\n", encoding="utf-8")
    build_dossier_stage(FRESH, "skeleton")
    return draft


def _reworded(root):
    draft = _skeleton(root)
    draft.write_text(SKELETON.replace("A budget.", "The decision sets it."), encoding="utf-8")
    return {"{question}": build_dossier_points(FRESH)["uncertain"][0]["id"]}


def _cut(root):
    draft = _skeleton(root)
    draft.write_text(SKELETON.replace(CUT, ""), encoding="utf-8")
    return {}


def _renamed(root):
    draft = root / FRESH
    draft.write_text("# Fresh\n\n## First\n\nSome text.\n", encoding="utf-8")
    dossier.init(draft, "survey")
    outline = f"# Fresh\n\n## One\n\nqueries:\n- drift\n\npicks:\n- `{SYNC}`, p. 1: A span.\n"
    (dossier.dossier_dir(draft) / "outline.md").write_text(outline, encoding="utf-8")
    return {"{pick}": span_digest("A span.")}


def _own_card(root):
    done = run_cli(root, "profile", "card", "copy", "ece", "mine")
    assert done.returncode == 0, done.stderr
    return {}


def _read(root):
    _own_card(root)
    said = {
        "kind": "wording",
        "quote": "a digital shadow",
        "term": "digital shadow",
        "why": "New here.",
        "fix": "a one-way copy",
        "rule": "Explain at first use.",
    }
    handoff = dossier.dossier_dir(root / SURVEY) / READER_JSON
    handoff.write_text(json.dumps({"section": None, "findings": [said]}), encoding="utf-8")
    argv = ("--card", "mine", "--formats", "md", "--json")
    done = run_cli(root, "review", "reader", SURVEY, *argv)
    assert done.returncode == 0, done.stderr
    return {"{finding}": json.loads(done.stdout)["findings"][0]["id"]}


def _known(root):
    found = _read(root)
    argv = ("--card", "mine", "--knows", found["{finding}"])
    done = run_cli(root, "review", "reader", SURVEY, *argv)
    assert done.returncode == 0, done.stderr
    return found


SETUPS = {
    "own_card": _own_card,
    "read": _read,
    "known": _known,
    "titled": _titled,
    "reworded": _reworded,
    "cut": _cut,
    "renamed": _renamed,
    "covered": _covered,
    "card_rejected": _card_rejected,
    "fresh": _fresh,
    "export": _export,
    "agenda": _agenda,
    "accepted": _accepted,
    "held": _held,
    "snapshot": _snapshot,
    "styled": _styled,
    "dismissed": _dismissed,
}


def _filled(case, root):
    found = SETUPS[case.setup](root) if case.setup else {}

    def fill(value):
        if isinstance(value, list):
            return [fill(item) for item in value]
        return found.get(value, value) if isinstance(value, str) else value

    request = {key: fill(value) for key, value in case.request.items()}
    return dataclasses.replace(case, request=request, argv=tuple(fill(w) for w in case.argv))


def _post(client, case):
    headers = {**AUTH, "Origin": BASE}
    said = client.post(
        "/api/confirm", json={"route": case.path, "body": case.request}, headers=headers
    )
    if said.status_code != 200 and case.vale and not VALE:
        return said
    assert said.status_code == 200, (case.label, said.text)
    body = {**case.request, "expect": said.json()["expect"]}
    return client.post(case.path, json=body, headers=headers)


def _its_own(calls, case):
    verb = rows.BY_NUMBER[case.row].verb
    assert {call.verb for call in calls} <= {verb, "draft gate"}, case.label
    return [call for call in calls if call.verb == verb]


@pytest.mark.parametrize("case", CASES, ids=[case.label for case in CASES])
def test_each_tier_4_route_writes_what_its_cli_line_writes(
    client, recorder, project, tmp_path, case
):
    filled = _filled(case, project)
    start = tmp_path / "start"
    _restore(start, project)
    before = files(project)
    cli_side = cli(filled)
    cli_changes = _changes(before, files(project))
    _restore(project, start)
    recorder.taken()
    response = _post(client, filled)
    changes = _changes(before, files(project))
    answer = response.json()
    if response.request.url.path == "/api/confirm":
        assert answer["refusal"] == cli_side[1]["refusal"], filled.label
        assert _kept(changes) == _kept(cli_changes) == {}, filled.label
        return
    payload = answer["payload"] if response.status_code == 200 else answer
    hidden = ROUTES[filled.path].unprinted
    shown = {key: value for key, value in payload.items() if key not in hidden}
    calls = _its_own(recorder.taken(), filled)
    compare(filled, response.status_code, shown, cli_side, calls, scope.UNRESTRICTED)
    assert response.status_code == 200 or (filled.vale and not VALE), (filled.label, answer)
    assert _kept(changes) == _kept(cli_changes), filled.label


def test_a_change_after_the_confirmation_is_409_and_writes_nothing(client, project):
    headers = {**AUTH, "Origin": BASE}
    route, body = "/api/draft/dossier/stamp", {"draft": SURVEY}
    said = client.post("/api/confirm", json={"route": route, "body": body}, headers=headers)
    (project / SURVEY).write_text("# Changed after the dialog opened\n", encoding="utf-8")
    before = files(project)
    answer = client.post(route, json={**body, "expect": said.json()["expect"]}, headers=headers)
    assert answer.status_code == 409
    assert files(project) == before


def test_two_snapshots_that_differ_only_in_when_they_were_taken_compare_equal(tmp_path):
    first, second = tmp_path / "a" / "snapshot.json", tmp_path / "b" / "snapshot.json"
    for path, when in ((first, "2026-12-05T11:45:29"), (second, "2026-12-05T11:45:30")):
        path.parent.mkdir()
        path.write_text(json.dumps({"label": "x", "taken_at": when}), encoding="utf-8")
    assert _digest(first) == _digest(second)
    second.write_text(json.dumps({"label": "y", "taken_at": "t"}), encoding="utf-8")
    assert _digest(first) != _digest(second)


def test_a_filed_reader_report_is_read_as_the_cli_prints_it(client, recorder, project):
    _read(project)
    case = Case(
        row=175,
        method="GET",
        path=READER,
        request={"draft": SURVEY},
        argv=("review", "reader", SURVEY),
    )
    document = run(client, recorder, case)
    assert [found["card"] for found in document["findings"]] == ["mine"]
