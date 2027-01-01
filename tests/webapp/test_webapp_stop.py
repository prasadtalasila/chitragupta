import io
import threading

import pytest

from chitragupta.core import report_staging
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _spare, _spare_worker
from tests.substitutes import fresh_filing_gate
from tests.webapp import _spare_builders as builders
from tests.webapp.test_webapp_spare import WAIT, WARM, Spawner, _answer, _piped, _until

pytestmark = pytest.mark.real_spare


@pytest.fixture
def spares():
    made = _spare.Spares(WARM, workers=1, slow_workers=1)
    yield made
    made.close()


def test_a_running_call_is_stopped_and_its_process_ends(spares, tmp_path):
    asked = spares.submit("a", builders.held, {"gate": str(tmp_path / "gate")})
    _until(asked.running)
    assert spares.stop(asked) is True
    with pytest.raises(_spare.Stopped):
        asked.result(timeout=WAIT)


def test_a_stop_ends_the_program_the_call_started(spares, tmp_path):
    pidfile = tmp_path / "pid"
    asked = spares.submit("a", builders.rendering, {"pidfile": str(pidfile)})
    _until(pidfile.exists)
    spares.stop(asked)
    with pytest.raises(_spare.Stopped):
        asked.result(timeout=WAIT)


def test_a_waiting_call_is_withdrawn_and_may_be_asked_again(spares, tmp_path):
    gate = str(tmp_path / "gate")
    first = spares.submit("a", builders.held, {"gate": gate})
    waiting = spares.submit("b", builders.held, {"gate": gate})
    assert spares.stop(waiting) is True
    with pytest.raises(_spare.Stopped):
        waiting.result(timeout=WAIT)
    again = spares.submit("b", builders.where, {})
    (tmp_path / "gate").touch()
    assert first.result(timeout=WAIT) and again.result(timeout=WAIT)


def test_a_finished_call_has_nothing_to_stop(spares):
    asked = spares.submit("a", builders.where, {})
    asked.result(timeout=WAIT)
    assert spares.stop(asked) is False


def test_a_stop_before_the_call_has_its_process_still_stops_it():
    spawner = Spawner()
    spares = _spare.Spares(WARM, spawn=spawner, workers=1, slow_workers=1)
    reached, go = threading.Event(), threading.Event()
    take = spares._take

    def held_take():
        reached.set()
        assert go.wait(WAIT)
        return take()

    spares._take = held_take
    asked = spares.submit("a", builders.where, {})
    assert reached.wait(WAIT)
    assert spares.stop(asked) is True
    go.set()
    with pytest.raises(_spare.Stopped):
        asked.result(timeout=WAIT)
    spares.close()


def test_an_answer_that_arrives_wins_over_a_stop():
    spawner = Spawner((_answer("done"), 0))
    spares = _spare.Spares(WARM, spawn=spawner, workers=1, slow_workers=1)
    spares.prime()
    child = spawner.children[0][1]
    reading, go = threading.Event(), threading.Event()
    read = child.stdout.read

    def held_read(size=-1):
        reading.set()
        assert go.wait(WAIT)
        return read(size)

    child.stdout.read = held_read
    asked = spares.submit("a", builders.where, {})
    assert reading.wait(WAIT)
    assert spares.stop(asked) is True
    go.set()
    assert asked.result(timeout=WAIT) == "done"
    spares.close()


def test_a_finished_call_does_not_free_the_guard_of_the_same_call_asked_again(spares, tmp_path):
    gate = str(tmp_path / "gate")
    first = spares.submit("a", builders.where, {})
    stale = spares._keys.get("a")
    first.result(timeout=WAIT)
    spares.submit("a", builders.held, {"gate": gate})
    spares._forget("a", stale)
    with pytest.raises(_spare.Dropped):
        spares.submit("a", builders.held, {"gate": gate})
    (tmp_path / "gate").touch()


def test_a_call_submitted_while_the_server_stops_is_refused_as_stopping(spares):
    spares.lanes.shutdown()
    with pytest.raises(Conflict, match="stopping"):
        spares.submit("a", builders.where, {})
    assert "a" not in spares._keys


def test_a_child_that_has_filed_its_report_answers_though_told_to_stop(tmp_path, monkeypatch):
    fresh_filing_gate(monkeypatch)
    gate = tmp_path / "gate"
    left = []
    monkeypatch.setattr(report_staging, "close", lambda: gate.touch() or False)
    sent, _ = _piped(_spare_worker.framed((builders.__name__, "held", {"gate": str(gate)})))
    out = io.BytesIO()
    with sent:
        _spare_worker.serve((), sent, out, left.append)
    assert left == []
    assert out.getvalue()


@pytest.mark.parametrize("builder", ["where", "missing"])
def test_a_child_told_to_stop_sends_neither_an_answer_nor_an_error(monkeypatch, builder):
    fresh_filing_gate(monkeypatch)
    assert report_staging.close() is True
    left = []
    sent, _ = _piped(_spare_worker.framed((builders.__name__, builder, {})), held=True)
    out = io.BytesIO()
    with sent:
        _spare_worker.serve((), sent, out, left.append)
    assert left == [_spare_worker.ORPHANED]
    assert out.getvalue() == b""
