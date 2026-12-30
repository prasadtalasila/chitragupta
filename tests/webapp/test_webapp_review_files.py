import os

import pytest

from chitragupta.core.review._report_files import KINDS
from tests.webapp.authored import HEADERS, SURVEY, TUTORIAL, UNIT_DRAFT

REVIEW = "content/review/dt-overview"


def _files(client, draft=SURVEY, **extra):
    return client.get("/api/review/files", params={"draft": draft, **extra}, headers=HEADERS)


def _reports(client, draft=SURVEY):
    answer = _files(client, draft)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_a_drafts_reports_are_its_files_on_disk_in_the_kinds_order(project, client):
    found = _reports(client)
    assert (found["draft"], found["folder"]) == (SURVEY, REVIEW)
    assert [report["kind"] for report in found["reports"]] == list(KINDS)
    for report in found["reports"][:-1]:
        assert report["md"] == f"{REVIEW}/survey.{report['kind']}.md"
        assert report["json"] == f"{REVIEW}/survey.{report['kind']}.json"
        assert (project / report["md"]).is_file()
        assert report["modified"].endswith("Z")


def test_a_kind_never_run_has_no_paths(project, client):
    for suffix in (".md", ".json"):
        (project / REVIEW / f"survey.quotation{suffix}").unlink()
    quotation = _reports(client)["reports"][KINDS.index("quotation")]
    assert quotation == {
        "kind": "quotation",
        "md": None,
        "json": None,
        "modified": None,
        "read": None,
        "answers": None,
        "stale": False,
    }


def test_a_report_with_only_its_markdown_names_no_json(project, client):
    (project / REVIEW / "survey.agenda.json").unlink()
    agenda = _reports(client)["reports"][0]
    assert agenda["md"] == f"{REVIEW}/survey.agenda.md" and agenda["json"] is None


def test_another_kind_on_disk_follows_alphabetically_and_other_drafts_files_do_not(project, client):
    (project / REVIEW / "survey.zeta.md").write_text("z", encoding="utf-8")
    (project / REVIEW / "survey.beta.json").write_text("{}", encoding="utf-8")
    (project / REVIEW / "survey.agenda.baseline.json").write_text("{}", encoding="utf-8")
    (project / REVIEW / "survey-two.agenda.md").write_text("x", encoding="utf-8")
    (project / REVIEW / "survey.notes.txt").write_text("x", encoding="utf-8")
    kinds = [report["kind"] for report in _reports(client)["reports"]]
    assert kinds == [*KINDS, "beta", "zeta"]


def test_a_draft_with_no_review_folder_has_every_kind_not_run(project, client):
    found = _reports(client, UNIT_DRAFT)
    assert [report["kind"] for report in found["reports"]] == list(KINDS)
    assert all(report["md"] is None and report["json"] is None for report in found["reports"])


@pytest.mark.parametrize("draft", ["papers/a.md", "config.toml", "content/review/x.md"])
def test_a_draft_outside_the_drafts_folder_is_refused(project, client, draft):
    assert _files(client, draft).status_code == 422


def test_a_draft_not_on_disk_is_404(project, client):
    assert _files(client, "content/drafts/nope.md").status_code == 404


def test_the_route_takes_no_other_parameter(project, client):
    assert _files(client, write="1").status_code == 422


def test_the_index_counts_each_listed_drafts_reports(project, client):
    for suffix in (".md", ".json"):
        (project / REVIEW / f"staleness-tutorial.quotation{suffix}").unlink()
    answer = client.get("/api/review/index", headers=HEADERS)
    assert answer.status_code == 200, answer.text
    counts = {entry["draft"]: entry["reports"] for entry in answer.json()["drafts"]}
    filed = {entry["draft"]: entry["filed_kinds"] for entry in answer.json()["drafts"]}
    assert filed[SURVEY] == [kind for kind in KINDS if kind != "reader"]
    assert filed[TUTORIAL] == [kind for kind in KINDS if kind not in ("quotation", "reader")]
    assert counts[SURVEY] == 8
    assert counts[TUTORIAL] == 7
    assert UNIT_DRAFT not in counts


def test_the_index_counts_reports_older_than_the_draft_as_stale(project, client):
    survey = project / SURVEY
    stamp = survey.stat().st_mtime_ns
    for suffix in (".md", ".json"):
        report = project / REVIEW / f"survey.support{suffix}"
        os.utime(report, ns=(stamp - 10**9, stamp - 10**9))
    answer = client.get("/api/review/index", headers=HEADERS)
    stale = {entry["draft"]: entry["stale"] for entry in answer.json()["drafts"]}
    assert stale[SURVEY] == 1
    kinds = {entry["draft"]: entry["stale_kinds"] for entry in answer.json()["drafts"]}
    assert kinds[SURVEY] == ["support"]
    support = next(r for r in _reports(client)["reports"] if r["kind"] == "support")
    assert support["stale"] is True


def test_the_index_takes_no_parameter(project, client):
    assert client.get("/api/review/index", params={"x": "1"}, headers=HEADERS).status_code == 422


def test_a_draft_named_with_brackets_finds_its_own_other_kinds(project, client):
    draft = "content/drafts/dt-overview/a[1].md"
    (project / draft).write_text("# A\n", encoding="utf-8")
    (project / REVIEW / "a[1].zeta.md").write_text("z", encoding="utf-8")
    (project / REVIEW / "a1.yolo.md").write_text("y", encoding="utf-8")
    kinds = [report["kind"] for report in _reports(client, draft)["reports"]]
    assert kinds == [*KINDS, "zeta"]
