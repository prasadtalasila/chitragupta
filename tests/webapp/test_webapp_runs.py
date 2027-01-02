import pytest

from chitragupta.webapp._runs import BUSY, OTHER_RUN, Dropped, InFlight
from tests.conftest import run_python

DRAFT = "content/drafts/a.md"
OTHER = "content/drafts/b.md"


def test_the_same_key_is_refused_until_released():
    held = InFlight()
    release = held.claim("scan{1}", DRAFT, "scan", ())
    with pytest.raises(Dropped) as refused:
        held.claim("scan{1}", DRAFT, "scan", ())
    assert str(refused.value) == BUSY
    release()
    held.claim("scan{1}", DRAFT, "scan", ())


def test_an_excluded_path_is_refused_on_the_same_draft_only():
    held = InFlight()
    held.claim("scan{a}", DRAFT, "scan", ("refile",))
    with pytest.raises(Dropped):
        held.claim("refile{a}", DRAFT, "refile", ("scan",))
    held.claim("refile{b}", OTHER, "refile", ("scan",))
    assert sorted(held) == ["refile{b}", "scan{a}"] and len(held) == 2


def test_a_hold_is_by_path_and_draft_until_released():
    held = InFlight()
    assert not held.holds("scan", DRAFT)
    release = held.claim("scan{a}", DRAFT, "scan", ())
    assert held.holds("scan", DRAFT)
    assert not held.holds("scan", OTHER)
    assert not held.holds("refile", DRAFT)
    release()
    assert not held.holds("scan", DRAFT)


def test_a_second_release_leaves_a_later_claim_held():
    held = InFlight()
    first = held.claim("scan{a}", DRAFT, "scan", ())
    first()
    held.claim("scan{a}", DRAFT, "scan", ())
    first()
    assert held.holds("scan", DRAFT)


def test_the_record_loads_no_web_framework():
    code = "import sys, chitragupta.webapp._runs as r; print('fastapi' in sys.modules)"
    assert run_python("-c", code).stdout.strip() == "False"


def test_another_run_of_the_same_route_says_its_options_were_not_run():
    held = InFlight()
    held.claim("scan{1}", DRAFT, "scan", ("scan",))
    with pytest.raises(Dropped) as refused:
        held.claim("scan{2}", DRAFT, "scan", ("scan",))
    assert str(refused.value) == OTHER_RUN
    assert refused.value.REASON == "busy"


def test_a_stop_reaches_the_runs_of_its_draft_and_check_only():
    record = InFlight()
    stopped = []
    releases = {}
    for key, draft, path in [
        ("a", "d.md", "/api/review/verbatim/scan/write"),
        ("b", "d.md", "/api/review/verbatim/refile"),
        ("c", "e.md", "/api/review/verbatim/refile"),
        ("d", "d.md", "/api/review/verbatimly"),
    ]:
        releases[key] = record.claim(key, draft, path, ())
        record.stoppable(key, lambda key=key: stopped.append(key) or True)
    assert record.stop("d.md", "/api/review/verbatim") is True
    assert sorted(stopped) == ["a", "b"]
    for release in releases.values():
        release()
    assert record.stop("d.md", "/api/review/verbatim") is False


def test_a_claim_with_nothing_to_stop_is_passed_over():
    record = InFlight()
    record.claim("a", "d.md", "/api/review/union/write", ())
    assert record.stop("d.md", "/api/review/union") is False
