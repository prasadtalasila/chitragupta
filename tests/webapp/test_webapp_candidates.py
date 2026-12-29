from chitragupta.core.review.citation_coverage.candidates import build_candidates
from tests.webapp.authored import HEADERS, SURVEY, confirmed

CHAPTER = "content/drafts/dt-overview/staleness-chapter.md"
CANDIDATES = "/api/review/candidates"
REPORT = "content/review/dt-overview/staleness-chapter.coverage.json"


def _get(client, draft=CHAPTER):
    answer = client.get(CANDIDATES, params={"draft": draft}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _run(client, draft=CHAPTER):
    answer = client.post(
        "/api/review/coverage/write", json={"draft": draft, "formats": ["md"]}, headers=HEADERS
    )
    assert answer.status_code == 200, answer.text
    return answer.json()


def _first(client, draft=CHAPTER):
    cards = _get(client, draft)["cards"]
    return next((row["citekey"] for card in cards for row in card["to_judge"]), None)


def test_an_unrun_draft_has_no_cards_and_nothing_running(project, client):
    (project / REPORT).unlink()
    found = _get(client)
    assert (found["report"], found["cards"], found["coverage_running"]) == ("missing", [], False)


def test_a_report_filed_before_queries_were_kept_reads_stale(project, client):
    assert _get(client)["report"] == "stale"


def test_run_coverage_takes_the_recorded_queries(project, client):
    assert _run(client)["queries"] == ["operator trust staleness silent divergence"]
    assert _get(client)["report"] == "current"


def test_the_route_serves_the_cli_payload_plus_what_is_running(project, client):
    _run(client)
    found = _get(client)
    built = build_candidates(project / CHAPTER)
    assert found["cards"] == built["cards"]
    assert set(found) == set(built) and found["coverage_running"] is False


def test_a_reject_then_an_unreject_go_through_the_persons_confirmation(project, client):
    survey = project / SURVEY
    survey.write_text(
        survey.read_text("utf-8").replace("@sample_ml_anomaly_2023", "@sample_dt_sync_2023"),
        "utf-8",
    )
    _run(client, SURVEY)
    key = _first(client, SURVEY)
    assert key == "sample_ml_anomaly_2023"
    rejected = confirmed(client, "/api/review/coverage/reject", {"draft": SURVEY, "reject": key})
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["payload"]["rejected_now"] == [key]
    assert key != _first(client, SURVEY)
    reasoned = confirmed(
        client, "/api/review/coverage/reject", {"draft": SURVEY, "reject": key, "reason": "dup"}
    )
    assert reasoned.json()["payload"]["reasoned_now"] == [key]
    undone = confirmed(client, "/api/review/coverage/unreject", {"draft": SURVEY, "unreject": key})
    assert undone.json()["payload"]["unrejected_now"] == [key]
    assert key == _first(client, SURVEY)


def test_a_reject_without_a_filed_report_is_refused(project, client):
    (project / REPORT).unlink()
    answer = confirmed(
        client,
        "/api/review/coverage/reject",
        {"draft": CHAPTER, "reject": "sample_dt_overview_2024"},
    )
    assert answer.status_code >= 400
    assert "--write" in answer.json()["refusal"]["message"]
