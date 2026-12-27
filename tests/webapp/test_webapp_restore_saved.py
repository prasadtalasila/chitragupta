import os
import shutil
import tarfile
import time

import pytest

from chitragupta.core import config
from chitragupta.core.draft.authorship import person_step
from chitragupta.core.draft.dossier import _archive_times
from chitragupta.core.draft.dossier._archive import build_dossier_restore, export
from chitragupta.core.draft.dossier._backups import build_dossier_backups, check_upload
from chitragupta.core.draft.dossier._versions import MANUAL, take
from chitragupta.core.review.results_view import build_results
from chitragupta.webapp._routes import _authored, project_authored
from tests.webapp.authored import HEADERS, SURVEY

ROUTE = next(
    route for route in project_authored.ROUTES if route.path == "/api/draft/dossier/restore/force"
)
FIGURES = "drafts/dt-overview/figures"
MORE = {
    f"{FIGURES}/loop.tex": "named",
    f"{FIGURES}/loop.txt": "named",
    f"{FIGURES}/loop.png": "beside",
    f"{FIGURES}/spare.tex": "named nowhere",
    "drafts/dt-overview/notes.bib": "loose",
    "review/dt-overview/survey.accepted.json": "{}",
    "review/dt-overview/survey.agenda.pdf": "a report's render",
    "dossiers/dt-overview/survey/skeleton-settled.json": "{}",
    "dossiers/dt-overview/survey/kept/by/hand.txt": "deep",
}


@pytest.fixture(params=["cli", "webapp"])
def restored(request):
    def run(archive):
        path = config.PROJECT_ROOT / archive
        if request.param == "cli":
            return build_dossier_restore(str(path), force=True)
        arguments = {"archive": str(path), "force": True, "snapshots": True}
        said = _authored.confirming(ROUTE, arguments)
        return _authored.perform(ROUTE, arguments, said["expect"])["payload"]

    return run


@pytest.fixture
def survey(project):
    draft = project / SURVEY
    for name, text in MORE.items():
        path = config.CONTENT_DIR / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    with draft.open("a", encoding="utf-8") as file:
        file.write("\n<!-- figure: figures/loop -->\n")
    person_step(draft)
    take(draft, trigger=MANUAL, label="first", with_dossier=True)
    return draft


def _files():
    return {
        path.relative_to(config.CONTENT_DIR).as_posix(): path.read_bytes()
        for path in config.CONTENT_DIR.rglob("*")
        if path.is_file()
    }


def _held(name):
    with tarfile.open(config.PROJECT_ROOT / name) as tar:
        return {member.name: tar.extractfile(member).read() for member in tar}


@pytest.mark.parametrize("gone", [False, True])
def test_every_edited_file_can_be_got_back(survey, restored, gone):
    export([], config.PROJECT_ROOT / "drafts-whole.tar.gz", with_rendered=True)
    whole = _held("drafts-whole.tar.gz")
    if gone:
        survey.unlink()
    for name in whole:
        path = config.CONTENT_DIR / name
        if path.is_file():
            path.write_bytes(path.read_bytes() + b"\n")
    edited = {name: raw for name, raw in _files().items() if name in whole and raw != whole[name]}
    assert {name.split("/")[0] for name in edited} == {"drafts", "dossiers", "review", "rendered"}

    saved = _held(restored("drafts-whole.tar.gz")["saved"])
    kept = [*saved.values()]
    for path in (config.DOSSIERS_DIR).rglob("versions/*-webapp-*/**/*"):
        if path.is_file():
            kept.append(path.read_bytes())
    lost = {
        name
        for name, raw in edited.items()
        if raw not in kept and _files()[name] != raw and not name.endswith("journal/person.jsonl")
    }
    assert lost == {name for name in edited if name.startswith("rendered/")}


@pytest.mark.parametrize("gone", [False, True])
def test_the_saved_file_is_listed_sent_and_restored_like_any_other(survey, restored, gone):
    export([], config.PROJECT_ROOT / "drafts-whole.tar.gz")
    if gone:
        survey.unlink()
    names = [f"{FIGURES}/spare.tex", "review/dt-overview/survey.accepted.json"]
    for name in names:
        (config.CONTENT_DIR / name).write_text("mine", encoding="utf-8")
    saved = restored("drafts-whole.tar.gz")["saved"]
    assert sorted(_held(saved)) == names
    listed = build_dossier_backups(str(survey))["backups"]
    assert "no drafts, 2 other files" in [
        entry["holds"] for entry in listed if entry["archive"] == saved
    ]
    check_upload(saved, SURVEY)
    restored(saved)
    assert [_files()[name] for name in names] == [b"mine"] * 2


def test_a_figure_is_no_draft_with_no_dossier_when_the_webapp_asks(survey):
    export([], config.PROJECT_ROOT / "drafts-whole.tar.gz")
    path = str(config.PROJECT_ROOT / "drafts-whole.tar.gz")
    said = _authored.confirming(ROUTE, {"archive": path, "force": True, "snapshots": True})
    assert not [line for line in said["details"] if "figures/" in line and "no dossier" in line]


REPORTS = "review/dt-overview/survey"
RENDERS = "rendered/dt-overview/survey"


def _age(hours, *names):
    when = time.time() - hours * 3600
    for path in [config.CONTENT_DIR / name for name in names] or config.CONTENT_DIR.rglob("*"):
        os.utime(path, (when, when))


def _stale(client):
    """The reviews that say so, whether Render does, and how many Home marks."""
    checks = build_results(config.PROJECT_ROOT / SURVEY)["checks"]
    rendered = client.get("/api/draft/rendered", params={"draft": SURVEY}, headers=HEADERS)
    index = client.get("/api/review/index", headers=HEADERS).json()["drafts"]
    home = next(each["stale"] for each in index if each["draft"] == SURVEY)
    return {each["aid"] for each in checks if each["stale"]}, rendered.json()["stale"], home


def test_what_was_filed_since_an_older_version_is_stale_once_it_is_back(survey, client, restored):
    _age(9)
    export(["dt-overview/survey"], config.PROJECT_ROOT / "drafts-v1.tar.gz", at="1")
    survey.write_text("# Written since\n", encoding="utf-8")
    _age(5, SURVEY.removeprefix("content/"))
    _age(1, *(name for name in _files() if name.startswith((REPORTS, RENDERS))))
    assert _stale(client) == (set(), False, 0)
    restored("drafts-v1.tar.gz")
    aids, render, home = _stale(client)
    assert {"support", "provenance", "verbatim"} <= aids and render and home > 5


def test_a_draft_that_comes_back_beside_reports_of_another_text_makes_them_stale(
    survey, client, restored
):
    _age(9)
    export(["dt-overview/survey"], config.PROJECT_ROOT / "drafts-v1.tar.gz", at="1")
    survey.unlink()
    _age(1, *(name for name in _files() if name.startswith((REPORTS, RENDERS))))
    restored("drafts-v1.tar.gz")
    aids, render, _ = _stale(client)
    assert "support" in aids and render


def test_a_backups_own_reports_stay_as_current_as_they_were(survey, client, restored):
    _age(5)
    _age(7, f"{REPORTS}.support.json", f"{REPORTS}.support.md")
    _age(4, f"{REPORTS}.verbatim.md", f"{RENDERS}.pdf", f"{RENDERS}.md")
    _age(3, f"{REPORTS}.verbatim.json")
    export([], config.PROJECT_ROOT / "drafts-whole.tar.gz", with_rendered=True)
    before = _stale(client)
    survey.write_text("# Written since\n", encoding="utf-8")
    restored("drafts-whole.tar.gz")
    assert _stale(client) == before == ({"support"}, False, 1)
    old, new = (config.CONTENT_DIR / f"{REPORTS}.verbatim.{each}" for each in ("md", "json"))
    assert old.stat().st_mtime < new.stat().st_mtime


def test_a_draft_that_did_not_change_keeps_its_time(survey, client, restored):
    _age(5)
    export([], config.PROJECT_ROOT / "drafts-whole.tar.gz")
    restored("drafts-whole.tar.gz")
    assert time.time() - survey.stat().st_mtime > 4 * 3600


def test_a_new_project_keeps_the_times_of_the_backup(survey, client, restored):
    _age(5)
    export([], config.PROJECT_ROOT / "drafts-whole.tar.gz", with_rendered=True)
    shutil.rmtree(config.CONTENT_DIR)
    restored("drafts-whole.tar.gz")
    assert time.time() - survey.stat().st_mtime > 4 * 3600


def test_a_restore_of_the_same_text_does_not_move_its_time_back(survey, client, restored):
    _age(9)
    export(["dt-overview/survey"], config.PROJECT_ROOT / "drafts-v1.tar.gz", at="1")
    text = survey.read_bytes()
    survey.write_text("# B\n", encoding="utf-8")
    _age(5, *(name for name in _files() if name.startswith((REPORTS, RENDERS))))
    survey.write_bytes(text)
    _age(1, SURVEY.removeprefix("content/"))
    before = _stale(client)
    assert "support" in before[0] and before[1]
    restored("drafts-v1.tar.gz")
    assert _stale(client) == before


def test_a_report_the_backup_had_as_stale_does_not_come_back_current(survey, client, restored):
    names = [f"{REPORTS}.support.{each}" for each in ("json", "md")]
    _age(5)
    _age(7, *names)
    export([], config.PROJECT_ROOT / "drafts-whole.tar.gz")
    for name in names:
        path = config.CONTENT_DIR / name
        path.write_bytes(path.read_bytes() + b"\n")
    assert _stale(client)[0] == set()
    restored("drafts-whole.tar.gz")
    assert _stale(client)[0] == {"support"}


NOW = 1_800_000_000


def _timed(*files, changed=(), stamp=None):
    """Each (name, hours ago in the backup, hours ago here or None); gives hours ago after."""
    members, here = [], {}
    for name, sent, live in files:
        member = tarfile.TarInfo(name)
        member.mtime = NOW - sent * 3600
        members.append(member)
        if live is not None:
            path = config.CONTENT_DIR / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
            os.utime(path, (NOW - live * 3600, NOW - live * 3600))
            here[name] = live
    kept = _archive_times.renew(members, set(changed))
    return [
        here[each.name] if each.name in kept else round((NOW - each.mtime) / 3600, 3)
        for each in members
    ]


TEXT, REPORT = "drafts/t/s.md", "review/t/s.support.json"


@pytest.fixture
def clock(isolated_config, monkeypatch):
    monkeypatch.setattr(_archive_times.time, "time", lambda: NOW)


@pytest.mark.parametrize(
    ("text", "report", "changed", "after"),
    [
        ((9, 2), None, (), [2]),
        ((2, 9), None, (), [9]),
        ((9, 2), None, (TEXT,), [0]),
        ((9, -1), None, (TEXT,), [-1]),
        ((9, 2), (8, 8), (REPORT,), [2, 2]),
        ((9, 2), (8, 8), (), [2, 8]),
        ((9, 2), (1, 8), (REPORT,), [2, 1]),
        ((9, 2), (10, 1), (REPORT,), [2, 10]),
        ((5, 9), (7, 1), (REPORT,), [9, 9]),
        ((9, 2), (10, 1), (TEXT,), [0, 1]),
        ((9, 2), (8, 8), (TEXT,), [0, 0]),
        ((9, 9), (8, None), (), [9, 8]),
        ((9, None), (8, None), (), [9, 8]),
    ],
)
def test_a_report_is_as_current_after_as_it_was_in_the_backup(clock, text, report, changed, after):
    files = [(TEXT, *text), *([(REPORT, *report)] if report else [])]
    assert _timed(*files, changed=changed) == after


@pytest.mark.parametrize("name", ["dossiers/t/s/scope.md", "drafts/t/s.bib", REPORT])
def test_no_file_gets_an_older_time_than_it_has(clock, name):
    if name != REPORT:
        assert _timed((name, 9, 2), changed=[name]) == [2]
    assert _timed((name, 1, 2), changed=[name]) == [1]


def test_a_report_with_no_text_in_the_backup_keeps_the_time_it_was_filed(clock):
    assert _timed((REPORT, 9, 2), changed=[REPORT]) == [9]


@pytest.mark.parametrize(
    ("source", "made", "moves"),
    [
        ("drafts/t/figures/f.tex", "review/t/s.figure.json", True),
        ("drafts/t/figures/f.tex", "review/t/s.support.json", False),
        ("drafts/t/figures/f.tex", "review/u/s.figure.json", False),
        ("dossiers/t/s/evidence.md", "rendered/t/s.evidence.pdf", True),
        ("dossiers/t/s/sections.md", "rendered/t/s.evidence.pdf", True),
        ("dossiers/t/s/evidence.md", "rendered/t/s.pdf", False),
        ("dossiers/t/s/scope.md", "rendered/t/s.evidence.pdf", False),
        ("drafts/t/s.v2.md", "rendered/t/s.v2.evidence.pdf", True),
        ("drafts/t/s.v2.md", "rendered/t/s.v2.pdf", True),
        ("drafts/t/s.v2.md", "review/t/s.v2.accepted.json", True),
        ("drafts/t/s.v2.md", "rendered/t/s.pdf", False),
    ],
)
def test_a_report_moves_with_what_it_was_made_from(clock, source, made, moves):
    assert _timed((source, 9, 5), (made, 8, None), changed=[source]) == [
        5 if source.endswith("scope.md") else 0,
        0 if moves else 8,
    ]


def test_a_folder_is_left_out(isolated_config):
    folder = tarfile.TarInfo("drafts/t")
    folder.type = tarfile.DIRTYPE
    assert _archive_times.renew([folder], set()) == set() and folder.mtime == 0
