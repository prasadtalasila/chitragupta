import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier._discover import build_dossier_discover
from chitragupta.core.refusals import NotFound, UsageRefused

INTEROP = "sample_std_interop_2021"


def test_paper_view_lists_each_draft(project):
    got = build_dossier_discover(paper="sample_dt_sync_2023")
    assert got["view"] == "paper"
    assert len(got["rows"]) == 4
    assert all("kept" in row["verdicts"] for row in got["rows"])
    assert all(row["in_ledger"] is True for row in got["rows"])
    assert got["drafts_read"] >= 4


def test_contested_view_needs_two_verdicts(project):
    survey = project / "dt-overview" / "survey" / "rejected.md"
    trust = project / "dt-overview" / "trust-chapter"
    shutil.copy(survey, trust / "rejected.md")
    got = build_dossier_discover(contested=True)
    row = next(r for r in got["rows"] if r["citekey"] == INTEROP)
    assert {"dt-overview/survey", "dt-overview/trust-chapter"} <= set(row["drafts"])
    assert len(row["rejected"]) == 2
    assert all(r["reason"] for r in row["rejected"])
    assert row["kept"]
    assert row["across_drafts"] is True


def test_contested_across_drafts_when_both_keep_and_reject(project):
    survey = project / "dt-overview" / "survey"
    trust = project / "dt-overview" / "trust-chapter"
    shutil.copy(survey / "rejected.md", trust / "rejected.md")
    text = (survey / "evidence.md").read_text(encoding="utf-8")
    block = text[text.index(f"## `{INTEROP}`") :].split("\n## ")[0]
    with (trust / "evidence.md").open("a", encoding="utf-8") as handle:
        handle.write("\n" + block.rstrip() + "\n")
    row = next(r for r in build_dossier_discover(contested=True)["rows"] if r["citekey"] == INTEROP)
    assert {k["draft"] for k in row["kept"]} >= {"dt-overview/survey", "dt-overview/trust-chapter"}
    assert {r["draft"] for r in row["rejected"]} == {k["draft"] for k in row["kept"]} & {
        "dt-overview/survey",
        "dt-overview/trust-chapter",
    }
    assert row["across_drafts"] is True


def test_contested_within_one_draft(project):
    got = build_dossier_discover(contested=True)
    row = next(r for r in got["rows"] if r["citekey"] == INTEROP)
    assert row["across_drafts"] is False
    assert row["drafts"] == ["dt-overview/survey"]


def test_draft_partial_path(project):
    got = build_dossier_discover(draft="trust")
    assert got["view"] == "draft"
    assert {r["draft"] for r in got["rows"]} == {"dt-overview/trust-chapter"}
    with pytest.raises(UsageRefused) as raised:
        build_dossier_discover(draft="staleness")
    assert "dt-overview/staleness-chapter" in str(raised.value)
    assert "dt-overview/staleness-tutorial" in str(raised.value)


def test_title_resolves_through_ledger(project):
    got = build_dossier_discover(title="Synchronisation Strategies")
    assert got["view"] == "paper"
    assert {r["citekey"] for r in got["rows"]} == {"sample_dt_sync_2023"}
    with pytest.raises(NotFound, match="retrieve search"):
        build_dossier_discover(title="zeppelin")


def test_title_matching_several_lists_candidates(project):
    with pytest.raises(UsageRefused, match="sample_dt_"):
        build_dossier_discover(title="digital")


def test_unknown_paper_hints_find(project):
    key = "sample_ml_anomaly_2023"
    for path in (project / "dt-overview").rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        if key not in text:
            continue
        if path.name in {"evidence.md", "rejected.md"}:
            blocks = text.split("\n## ")
            text = "\n## ".join(b for b in blocks if key not in b)
        else:
            text = text.replace(key, "")
        path.write_text(text, encoding="utf-8")
    for path in config.DRAFTS_DIR.rglob("*"):
        if path.is_file() and key in path.read_text(encoding="utf-8"):
            path.write_text(path.read_text(encoding="utf-8").replace(key, ""), encoding="utf-8")
    with pytest.raises(NotFound, match='dossier discover "<text>"'):
        build_dossier_discover(paper=key)


def test_limit_marks_truncated(project):
    assert build_dossier_discover(paper="sample_dt_sync_2023", limit=1)["truncated"] is True
    assert build_dossier_discover(paper="sample_dt_sync_2023")["truncated"] is False


def test_rows_carry_draft_path(project):
    rows = build_dossier_discover(paper="sample_dt_sync_2023")["rows"]
    by_draft = {r["draft"]: r["path"] for r in rows}
    assert by_draft["dt-overview/trust-chapter"].endswith(".tex")
    assert by_draft["dt-overview/survey"].endswith(".md")
    assert by_draft["dt-overview/survey"].startswith("content/drafts/")


def test_path_is_relative_to_project_root_when_content_dir_is_nested(project, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent.parent)
    rows = build_dossier_discover(paper="sample_dt_sync_2023")["rows"]
    row = next(r for r in rows if r["draft"] == "dt-overview/survey")
    assert row["path"] == f"{config.CONTENT_DIR.parent.name}/content/drafts/dt-overview/survey.md"


def test_path_outside_project_root_is_null(project, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path / "elsewhere")
    rows = build_dossier_discover(paper="sample_dt_sync_2023")["rows"]
    assert all(r["path"] is None for r in rows)


def test_missing_draft_path_is_null(project):
    (config.DRAFTS_DIR / "dt-overview" / "survey.md").unlink()
    rows = build_dossier_discover(paper="sample_dt_sync_2023")["rows"]
    assert next(r for r in rows if r["draft"] == "dt-overview/survey")["path"] is None


def test_one_view_only(project):
    with pytest.raises(UsageRefused):
        build_dossier_discover(paper="sample_dt_sync_2023", contested=True)
    with pytest.raises(UsageRefused):
        build_dossier_discover()


def test_find_view_carries_ledger_flag(project):
    got = build_dossier_discover("synchronisation")
    assert got["view"] == "find"
    assert got["rows"]
    assert all(r["in_ledger"] is True for r in got["rows"])


def test_no_ledger_leaves_in_ledger_none(project):
    for path in config.CONTENT_DIR.glob("ledger.sqlite*"):
        path.unlink()
    got = build_dossier_discover(paper="sample_dt_sync_2023")
    assert got["rows"]
    assert all(r["in_ledger"] is None for r in got["rows"])


def test_no_dossiers_is_empty_not_error(isolated_config):
    got = build_dossier_discover("anything")
    assert got["rows"] == []
    assert got["notes"]


def test_limit_caps_rows(project):
    assert len(build_dossier_discover(paper="sample_dt_sync_2023", limit=1)["rows"]) == 1
