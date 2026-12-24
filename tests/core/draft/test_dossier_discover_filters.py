import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core.draft.dossier._discover import build_dossier_discover
from chitragupta.core.draft.dossier._discover_rows import collect
from chitragupta.core.draft.dossier._discover_topics import paper_topics
from chitragupta.core.refusals import NotFound, UsageRefused

INTEROP = "sample_std_interop_2021"
SYNC = "sample_dt_sync_2023"
ANOMALY = "sample_ml_anomaly_2023"
SURVEY = "dt-overview/survey"
ZERO = {"drafts": 0, "papers": 0, "kept": 0, "rejected": 0, "cited": 0, "citations": 0}


def _pairs():
    got = collect()
    return {(j.draft, j.citekey) for j in got.judgements} | {
        (c.draft, c.citekey) for c in got.citations
    }


def test_blank_call_answers_every_pair(project):
    got = build_dossier_discover(limit=1000)
    assert got["view"] == "paper"
    assert got["group_by"] == "paper"
    assert got["summary"]["drafts"] == 4
    assert got["total"] == len(_pairs())
    assert [(r["citekey"], r["draft"]) for r in got["rows"]] == sorted((k, d) for d, k in _pairs())
    assert build_dossier_discover(limit=1)["truncated"] is True


def test_filters_narrow_together(project):
    got = build_dossier_discover(paper=SYNC, draft="survey")
    assert [r["draft"] for r in got["rows"]] == [SURVEY]


def test_verdict_rejected(project):
    got = build_dossier_discover(verdict="rejected")
    assert [(r["draft"], r["citekey"]) for r in got["rows"]] == [(SURVEY, INTEROP)]


def test_verdict_kept(project):
    got = build_dossier_discover(verdict="kept", limit=1000)
    assert got["rows"]
    assert all("kept" in r["verdicts"] for r in got["rows"])


def test_verdict_cited_needs_a_citation(project):
    got = build_dossier_discover(verdict="cited", limit=1000)
    assert got["rows"]
    assert all(r["citations"] for r in got["rows"])
    assert got["summary"]["cited"] == len(got["rows"])


def test_contested_within_a_draft_filter(project):
    got = build_dossier_discover(draft="survey", verdict="contested")
    assert got["view"] == "contested"
    assert [r["citekey"] for r in got["rows"]] == [INTEROP]
    shortcut = build_dossier_discover(contested=True)["rows"]
    assert shortcut == build_dossier_discover(verdict="contested")["rows"]


def _drop_kept(evidence, key):
    blocks = evidence.read_text(encoding="utf-8").split("\n## ")
    evidence.write_text(
        "\n## ".join(b for b in blocks if not b.startswith(f"`{key}`")), encoding="utf-8"
    )


def test_contested_across_drafts_first(project):
    survey = project / "dt-overview" / "survey"
    trust = project / "dt-overview" / "trust-chapter"
    _drop_kept(trust / "evidence.md", ANOMALY)
    rejected = survey / "rejected.md"
    head = rejected.read_text(encoding="utf-8")
    (trust / "rejected.md").write_text(head, encoding="utf-8")
    row = f"| `{ANOMALY}` | anomaly detection | covered elsewhere |\n"
    rejected.write_text(head + row, encoding="utf-8")
    rows = build_dossier_discover(contested=True)["rows"]
    assert [(r["citekey"], r["across_drafts"]) for r in rows] == [(INTEROP, True), (ANOMALY, False)]


def test_contested_orders_within_one_draft_by_citekey(project):
    survey = project / "dt-overview" / "survey"
    rejected = survey / "rejected.md"
    row = f"| `{SYNC}` | staleness | covered elsewhere |\n"
    rejected.write_text(rejected.read_text(encoding="utf-8") + row, encoding="utf-8")
    rows = build_dossier_discover(draft="survey", verdict="contested")["rows"]
    assert [r["citekey"] for r in rows] == [SYNC, INTEROP]


def test_group_by_draft_orders_by_draft(project):
    got = build_dossier_discover(group_by="draft", limit=1000)
    assert got["view"] == "draft"
    assert got["group_by"] == "draft"
    pairs = [(r["draft"], r["citekey"]) for r in got["rows"]]
    assert pairs == sorted(pairs)
    assert len(pairs) == len(_pairs())


def test_group_by_paper_keeps_card_rows(project):
    got = build_dossier_discover(draft="survey", group_by="paper")
    assert got["view"] == "paper"
    assert {r["draft"] for r in got["rows"]} == {SURVEY}


def test_group_by_topic_counts_filtered_pairs(project):
    got = build_dossier_discover(group_by="topic", draft="survey")
    assert got["view"] == "topics"
    assert got["group_by"] == "topic"
    for row in got["rows"]:
        assert row["used"] + row["rejected"] + row["unused"] == row["members"]
    whole = {r["topic"]: r for r in build_dossier_discover(topics=True)["rows"]}
    assert all(r["used"] <= whole[r["topic"]]["used"] for r in got["rows"])
    one = build_dossier_discover(topic="digital twin", group_by="topic", draft="survey")
    assert one["view"] == "topic"
    assert all(e["draft"] == SURVEY for r in one["rows"] for e in r["kept"] + r["cited"])


def test_group_by_topic_with_a_paper_lists_only_its_topics(project):
    got = build_dossier_discover(group_by="topic", paper=SYNC)
    assert got["view"] == "topics"
    assert {r["topic"] for r in got["rows"]} == {t["label"] for t in paper_topics()[SYNC]}
    assert all(r["used"] + r["rejected"] + r["unused"] == r["members"] for r in got["rows"])


def _counts(rows):
    return {r["topic"]: (r["used"], r["rejected"], r["unused"]) for r in rows}


def test_a_paper_picks_the_topics_and_leaves_their_counts_whole(project):
    whole = _counts(build_dossier_discover(topics=True)["rows"])
    got = _counts(build_dossier_discover(topics=True, paper=SYNC)["rows"])
    assert got and got == {topic: whole[topic] for topic in got}


@pytest.mark.parametrize("asked", [{"contested": True}, {"verdict": "rejected"}])
def test_a_verdict_leaves_the_topic_counts_whole_and_says_so(project, asked):
    whole = build_dossier_discover(topics=True)["rows"]
    got = build_dossier_discover(topics=True, **asked)
    assert got["rows"] == whole
    assert any("every verdict" in note for note in got["notes"])
    label = whole[0]["topic"]
    alone = build_dossier_discover(topic=label, group_by="topic")["rows"]
    assert build_dossier_discover(topic=label, group_by="topic", **asked)["rows"] == alone


def test_query_narrows_other_filters(project):
    got = build_dossier_discover("staleness", draft="survey")
    assert got["view"] == "paper"
    assert INTEROP in {r["citekey"] for r in got["rows"]}
    assert {r["draft"] for r in got["rows"]} == {SURVEY}
    hits = build_dossier_discover("staleness", limit=1000)["rows"]
    assert {(r["draft"], r["citekey"]) for r in got["rows"]} == {
        (h["draft"], h["citekey"]) for h in hits if h["draft"] == SURVEY
    }
    narrow = build_dossier_discover("interoperability", draft="survey")["rows"]
    assert INTEROP in {r["citekey"] for r in narrow}
    assert len(narrow) < len(got["rows"])


def test_topic_filter_with_other_filters_gives_cards(project):
    got = build_dossier_discover(topic="digital twin", draft="survey")
    assert got["view"] == "paper"
    assert got["filters"]["topic"] == "digital twin"
    assert {r["draft"] for r in got["rows"]} == {SURVEY}


def test_paper_key_outside_ledger_resolves_as_key(project):
    con = ledger.connect()
    con.execute("DELETE FROM items WHERE citekey = ?", (ANOMALY,))
    con.commit()
    con.close()
    got = build_dossier_discover(paper=ANOMALY)
    assert got["rows"]
    assert {r["citekey"] for r in got["rows"]} == {ANOMALY}
    assert all(r["in_ledger"] is False for r in got["rows"])


def test_paper_title_words_resolve(project):
    got = build_dossier_discover(paper="Synchronisation Strategies")
    assert {r["citekey"] for r in got["rows"]} == {SYNC}
    assert got["filters"]["paper"] == SYNC
    with pytest.raises(UsageRefused, match="sample_dt_"):
        build_dossier_discover(paper="digital")


def test_paper_no_key_no_title(project):
    with pytest.raises(NotFound, match="citekey") as caught:
        build_dossier_discover(paper="nonexistentword")
    assert "title" in str(caught.value)
    with pytest.raises(NotFound, match="retrieve search"):
        build_dossier_discover(paper="no such words")


@pytest.mark.parametrize(
    "asked",
    [
        {"title": "Synchronisation", "paper": SYNC},
        {"contested": True, "verdict": "kept"},
        {"topics": True, "group_by": "draft"},
        {"verdict": "maybe"},
        {"group_by": "section"},
    ],
)
def test_conflicting_shortcuts_refused(project, asked):
    with pytest.raises(UsageRefused):
        build_dossier_discover(**asked)


def test_narrowed_to_nothing_is_empty(project):
    got = build_dossier_discover(paper=SYNC, verdict="rejected")
    assert got["rows"] == []
    assert got["summary"] == ZERO
    assert got["notes"]


@pytest.mark.parametrize(
    ("asked", "same"),
    [
        ({"verdict": ""}, {}),
        ({"group_by": ""}, {}),
        ({"contested": True, "verdict": ""}, {"contested": True}),
    ],
)
def test_blank_verdict_or_grouping_means_all(project, asked, same):
    got = build_dossier_discover(**asked)
    assert got["rows"] == build_dossier_discover(**same)["rows"]
    assert got["view"] == build_dossier_discover(**same)["view"]


@pytest.mark.parametrize(
    ("asked", "view", "group_by"),
    [
        ({"verdict": "contested", "group_by": "draft"}, "contested", "draft"),
        ({"verdict": "contested", "group_by": "paper"}, "contested", "paper"),
        ({"contested": True}, "contested", "paper"),
        ({"query": "staleness"}, "find", "paper"),
        ({"query": "staleness", "group_by": "draft"}, "draft", "draft"),
        ({"topics": True}, "topics", "topic"),
    ],
)
def test_group_by_echoes_the_grouping_asked(project, asked, view, group_by):
    got = build_dossier_discover(**asked)
    assert got["view"] == view
    assert got["group_by"] == got["filters"]["group_by"] == group_by


def test_summary_counts_before_the_cut(project):
    cut = build_dossier_discover(limit=1)
    assert len(cut["rows"]) == 1
    assert cut["summary"] == build_dossier_discover(limit=1000)["summary"]
    assert cut["summary"]["citations"] >= cut["summary"]["cited"] > 0


def test_filters_echo_resolved_values(project):
    got = build_dossier_discover(draft="trust", topic="Digital Twin")
    assert got["filters"]["draft"] == "dt-overview/trust-chapter"
    assert got["filters"]["topic"] == "digital twin"
    assert got["filters"]["group_by"] == got["group_by"] == "paper"
    title = build_dossier_discover(title="Synchronisation")["filters"]
    assert (title["paper"], title["title"]) == (SYNC, "Synchronisation")
    assert build_dossier_discover(contested=True)["filters"]["verdict"] == "contested"


def test_no_dossiers_keeps_raw_filters(isolated_config):
    got = build_dossier_discover(paper=SYNC, draft="survey")
    assert got["rows"] == []
    assert got["summary"] == ZERO
    assert got["filters"]["draft"] == "survey"
