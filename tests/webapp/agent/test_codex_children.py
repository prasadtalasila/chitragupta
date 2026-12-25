import pytest

from chitragupta.webapp.agent._codex_children import Children
from chitragupta.webapp.agent.adapter import Background


def _spawn(status="completed", tool="spawnAgent", threads=("c1",)):
    item = {
        "type": "collabAgentToolCall",
        "tool": tool,
        "status": status,
        "receiverThreadIds": [*threads, 7],
    }
    return "item/completed", {"threadId": "main", "item": item}


def test_a_spawn_names_its_children_and_never_the_main_thread():
    children = Children()
    assert children.seen(*_spawn(threads=("c1", "main")), "main") == [Background(("c1",))]
    assert children.seen(*_spawn(threads=("c1",)), "main") == []


@pytest.mark.parametrize(
    "spawn", [_spawn(status="inProgress"), _spawn(tool="wait"), _spawn(threads=())]
)
def test_a_call_that_spawns_no_new_child_moves_nothing(spawn):
    assert Children().seen(*spawn, "main") == []


def test_a_child_runs_from_its_turns_start_to_its_turns_end():
    children = Children()
    assert children.seen("turn/started", {"threadId": "c1"}, "main") == [Background(("c1",))]
    assert children.seen("turn/started", {"threadId": "c2"}, "main") == [Background(("c1", "c2"))]
    assert children.seen("turn/completed", {"threadId": "c1"}, "main") == [Background(("c2",))]
    assert children.seen("turn/completed", {"threadId": "c1"}, "main") == []


@pytest.mark.parametrize("status, ends", [("active", False), ("idle", True), ("systemError", True)])
def test_a_child_no_longer_active_has_ended(status, ends):
    children = Children()
    children.seen(*_spawn(), "main")
    found = children.seen(
        "thread/status/changed", {"threadId": "c1", "status": {"type": status}}, "main"
    )
    assert found == ([Background(())] if ends else [])


@pytest.mark.parametrize("thread", ["main", None, 3])
def test_the_main_threads_turn_and_a_message_with_no_thread_move_nothing(thread):
    children = Children()
    for method in ("turn/started", "turn/completed", "thread/status/changed"):
        assert children.seen(method, {"threadId": thread}, "main") == []


def test_a_lost_process_ends_every_child_once():
    children = Children()
    children.seen("turn/started", {"threadId": "c1"}, "main")
    assert children.lost() == [Background(())]
    assert children.lost() == []


def test_only_a_running_child_whose_turn_is_known_can_be_stopped():
    children = Children()
    children.seen(*_spawn(threads=("c1", "c2")), "main")
    children.seen("turn/started", {"threadId": "c1", "turn": {"id": "t1"}}, "main")
    children.seen("turn/started", {"threadId": "c3", "turn": {}}, "main")
    children.seen("item/started", {"threadId": "c1", "turnId": "t0"}, "main")
    assert children.turns() == [("c1", "t1")]
    children.seen("turn/completed", {"threadId": "c1"}, "main")
    assert children.turns() == []
