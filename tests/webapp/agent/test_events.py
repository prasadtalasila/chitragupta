import json
import typing

from chitragupta.webapp.agent import events


def test_an_event_is_one_sse_message_with_its_seq_and_kind():
    event = {"kind": "text", "seq": 7, "agent": None, "delta": "a\nb é"}
    frame = events.encode(event)
    head, rest = frame.split(b"\ndata: ")
    assert head == b"id: 7\nevent: text"
    assert rest.endswith(b"\n\n")
    assert b"\n" not in rest[:-2]
    assert json.loads(rest) == event


def test_a_lone_surrogate_still_encodes():
    frame = events.encode({"kind": "text", "seq": 1, "agent": None, "delta": "\ud800"})
    assert b"\\ud800" in frame


def test_every_kind_has_kind_seq_and_agent_first():
    for kind in typing.get_args(events.AgentEvent):
        assert list(kind.__annotations__)[:3] == ["kind", "seq", "agent"]
