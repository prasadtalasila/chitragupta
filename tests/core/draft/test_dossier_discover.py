import json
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


PAPER_KEYS = {"draft", "citekey", "in_ledger", "topics", "verdicts", "judgements", "citations"}
DRAFT_KEYS = {"draft", "citekey", "in_ledger", "verdicts", "reasons", "cited", "sections"}
CONTESTED_KEYS = {"citekey", "in_ledger", "drafts", "across_drafts", "kept", "rejected"}
TOPIC_KEYS = {
    "topic",
    "citekey",
    "score",
    "in_ledger",
    "kept",
    "rejected",
    "cited",
    "used",
    "unused",
}
TOPICS_KEYS = {"topic", "members", "used", "rejected", "unused"}
FIND_KEYS = {"kind", "draft", "citekey", "in_ledger", "body", "rank"}


@pytest.mark.parametrize(
    ("asked", "view", "keys"),
    [
        ({"paper": "sample_dt_sync_2023"}, "paper", PAPER_KEYS),
        ({"title": "Synchronisation"}, "paper", PAPER_KEYS),
        ({"draft": "trust"}, "draft", DRAFT_KEYS),
        ({"contested": True}, "contested", CONTESTED_KEYS),
        ({"topic": "digital twin"}, "topic", TOPIC_KEYS),
        ({"topics": True}, "topics", TOPICS_KEYS),
        ({"query": "staleness"}, "find", FIND_KEYS),
    ],
)
def test_legacy_calls_keep_their_view_and_keys(project, asked, view, keys):
    got = build_dossier_discover(**asked)
    assert got["view"] == view
    assert got["rows"]
    assert all(keys <= row.keys() for row in got["rows"])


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


def _topic_set():
    return json.loads(config.TOPIC_SET_PATH.read_text(encoding="utf-8"))["topics"]


def test_topic_view_uses_sample_topic_set(project):
    topic = next(t for t in _topic_set() if t["label"] == "digital twin")
    got = build_dossier_discover(topic="digital twin")
    assert got["view"] == "topic"
    assert [r["citekey"] for r in got["rows"]] == [m["citekey"] for m in topic["members"]]
    for row in got["rows"]:
        assert row["unused"] == (not row["kept"] and not row["rejected"])
    sync = next(r for r in got["rows"] if r["citekey"] == "sample_dt_sync_2023")
    assert sync["kept"]
    assert all(e["path"] for e in sync["kept"])
    assert sync["score"] == 0.322219


def test_topic_view_matches_label_case_insensitively(project):
    got = build_dossier_discover(topic="Digital Twin")
    assert {r["topic"] for r in got["rows"]} == {"digital twin"}


def test_topic_missing_artefact_refuses(project):
    config.TOPIC_SET_PATH.unlink()
    with pytest.raises(NotFound, match="enrich"):
        build_dossier_discover(topic="digital twin")
    with pytest.raises(NotFound, match="enrich"):
        build_dossier_discover(topics=True)


def test_paper_view_lists_topics(project):
    expected = [
        t["label"]
        for t in _topic_set()
        if any(m["citekey"] == "sample_dt_sync_2023" for m in t["members"])
    ]
    rows = build_dossier_discover(paper="sample_dt_sync_2023")["rows"]
    assert expected
    for row in rows:
        assert [t["label"] for t in row["topics"]] == expected
        assert all("score" in t for t in row["topics"])


def test_paper_view_without_topic_set_has_no_topics(project):
    config.TOPIC_SET_PATH.unlink()
    rows = build_dossier_discover(paper="sample_dt_sync_2023")["rows"]
    assert rows
    assert all(row["topics"] == [] for row in rows)


def test_topics_summary_counts(project):
    got = build_dossier_discover(topics=True)
    assert got["view"] == "topics"
    assert [r["topic"] for r in got["rows"]] == [t["label"] for t in _topic_set()]
    for row in got["rows"]:
        assert row["used"] + row["rejected"] + row["unused"] == row["members"]
        assert row["members"] == len(
            next(t for t in _topic_set() if t["label"] == row["topic"])["members"]
        )
    assert not got["truncated"]


def test_topic_unknown_label_refuses_with_closest(project):
    labels = [t["label"] for t in _topic_set()]
    with pytest.raises(NotFound) as caught:
        build_dossier_discover(topic="no such topic here")
    message = str(caught.value)
    assert len([label for label in labels if label in message]) == min(5, len(labels))


def test_topics_ignores_limit(project):
    got = build_dossier_discover(topics=True, limit=1)
    assert len(got["rows"]) == len(_topic_set())
    assert not got["truncated"]


def test_topic_returns_every_member_despite_limit(project):
    topic = next(t for t in _topic_set() if t["label"] == "digital twin")
    got = build_dossier_discover(topic="digital twin", limit=1)
    assert len(got["rows"]) == len(topic["members"])


def _strip_evidence(key):
    for path in config.DOSSIERS_DIR.rglob("*.md"):
        blocks = path.read_text(encoding="utf-8").split("\n## ")
        kept = [b for i, b in enumerate(blocks) if not b.lstrip("## ").startswith(f"`{key}`")]
        lines = "\n## ".join(kept).splitlines(keepends=True)
        path.write_text("".join(ln for ln in lines if key not in ln), encoding="utf-8")


def test_topics_counts_cited_member_as_used(project):
    key = "sample_std_interop_2021"
    before = next(r for r in build_dossier_discover(topics=True)["rows"] if r["topic"] == "topic-1")
    _strip_evidence(key)
    view = build_dossier_discover(topic="topic-1")
    row = next(r for r in view["rows"] if r["citekey"] == key)
    assert row["kept"] == [] and row["rejected"] == []
    assert row["cited"]
    assert row["used"] and not row["unused"]
    after = next(r for r in build_dossier_discover(topics=True)["rows"] if r["topic"] == "topic-1")
    assert after["used"] == before["used"]
    assert after["used"] + after["rejected"] + after["unused"] == after["members"]


LONG = "A long claim about interoperability. " * 20


def _lengthen_claim(project, key):
    path = project / "dt-overview" / "survey" / "evidence.md"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    head = next(i for i, x in enumerate(lines) if x.startswith("## ") and key in x)
    claim = next(i for i in range(head, len(lines)) if lines[i].startswith("claim:"))
    lines[claim] = f"claim: {LONG}\n"
    path.write_text("".join(lines), encoding="utf-8")


def test_list_views_clip_text_and_paper_view_keeps_it(project):
    _lengthen_claim(project, INTEROP)
    row = next(r for r in build_dossier_discover(contested=True)["rows"] if r["citekey"] == INTEROP)
    assert len(row["kept"][0]["claim"]) == 240
    assert row["kept"][0]["claim"].endswith("…")
    paper = build_dossier_discover(paper=INTEROP)["rows"]
    claims = [j["claim"] for r in paper for j in r["judgements"] if j["claim"]]
    assert LONG.strip() in claims


def test_total_counts_rows_before_limit(project):
    full = build_dossier_discover(paper="sample_dt_sync_2023")
    cut = build_dossier_discover(paper="sample_dt_sync_2023", limit=1)
    assert cut["truncated"] is True
    assert len(cut["rows"]) == 1
    assert cut["total"] == len(full["rows"]) == 4
    assert full["total"] == len(full["rows"])
    assert build_dossier_discover(topics=True)["total"] == len(_topic_set())


def test_draft_selects_capitalised_name_with_prefix_sibling(project):
    for name in ("Overview", "Overview-2"):
        target = project / "dt-overview" / name
        shutil.copytree(
            project / "dt-overview" / "survey", target, ignore=shutil.ignore_patterns("versions")
        )
    assert (
        build_dossier_discover(draft="dt-overview/Overview")["rows"][0]["draft"]
        == "dt-overview/Overview"
    )


def test_blank_title_refuses(project):
    with pytest.raises(UsageRefused, match="at least one word"):
        build_dossier_discover(title="   ")


def test_title_without_ledger_refuses(project):
    for path in config.CONTENT_DIR.glob("ledger.sqlite*"):
        path.unlink()
    with pytest.raises(NotFound, match="No readable ledger"):
        build_dossier_discover(title="state synchronisation")


def test_unknown_draft_refuses_with_the_dossiers(project):
    with pytest.raises(NotFound, match="dt-overview/survey"):
        build_dossier_discover(draft="no-such-dossier")


def test_limit_below_one_refuses(project):
    with pytest.raises(UsageRefused, match="--limit"):
        build_dossier_discover(paper="sample_dt_sync_2023", limit=0)


def test_topic_lists_a_draft_once_when_it_rejects_a_paper_twice(project):
    rejected = project / "dt-overview" / "survey" / "rejected.md"
    row = f"| `{INTEROP}` | interoperability standards | already covered by the overview |\n"
    rejected.write_text(rejected.read_text(encoding="utf-8") + row, encoding="utf-8")
    got = build_dossier_discover(topic="digital twin")
    interop = next(r for r in got["rows"] if r["citekey"] == INTEROP)
    assert [e["draft"] for e in interop["rejected"]].count("dt-overview/survey") == 1


def test_paper_row_judgements_carry_file_and_line(project):
    got = build_dossier_discover(paper=INTEROP)
    row = next(r for r in got["rows"] if r["draft"] == "dt-overview/survey")
    assert [(j["file"], j["line"]) for j in row["judgements"]] == [
        ("evidence.md", 27),
        ("rejected.md", 5),
    ]


def test_draft_row_carries_judgements_and_citations(project):
    got = build_dossier_discover(draft="dt-overview/survey")
    row = next(r for r in got["rows"] if r["citekey"] == "sample_dt_sync_2023")
    assert any(isinstance(c["line"], int) and c["line"] > 0 for c in row["citations"])
    assert any(j["verdict"] == "kept" and j["file"] == "evidence.md" for j in row["judgements"])


def test_contested_entries_carry_lines_and_citations(project):
    got = build_dossier_discover(contested=True)
    row = next(r for r in got["rows"] if r["citekey"] == INTEROP)
    kept = next(k for k in row["kept"] if k["draft"] == "dt-overview/survey")
    rejected = next(k for k in row["rejected"] if k["draft"] == "dt-overview/survey")
    assert (kept["file"], kept["line"]) == ("evidence.md", 27)
    assert kept["citations"] and all(c["line"] > 0 for c in kept["citations"])
    assert (rejected["file"], rejected["line"]) == ("rejected.md", 5)


def test_rows_carry_title_from_ledger(project):
    paper = build_dossier_discover(paper="sample_dt_sync_2023")["rows"][0]
    assert paper["title"] == "State Synchronisation Strategies for Operational Digital Twins"
    assert build_dossier_discover(draft="dt-overview/survey")["rows"][0]["title"]
    assert build_dossier_discover(contested=True)["rows"][0]["title"]
    for path in config.CONTENT_DIR.glob("ledger.sqlite*"):
        path.unlink()
    assert build_dossier_discover(paper="sample_dt_sync_2023")["rows"][0]["title"] is None
