import asyncio
import json

from chitragupta.webapp import _jobs_buffer
from chitragupta.webapp._jobs_buffer import Buffer, Line, Reader, encode
from chitragupta.webapp._jobs_events import RUNNER_KINDS
from tests.conftest import REPO_ROOT
from tests.webapp.jobs.kit import parse

SCHEMAS = REPO_ROOT / "assets" / "schemas"
SEQUENCE = ["start", "notice", "progress", "stale", "progress", "result"]


def _line(n, kind="notice", text=None):
    return Line(n, kind, text or json.dumps({"kind": kind, "n": n}))


def _kinds_of(path):
    schema = json.loads((SCHEMAS / path).read_text(encoding="utf-8"))
    found = set()
    for member in schema["anyOf"]:
        kind = schema["$defs"][member["$ref"].rsplit("/", 1)[1]]["properties"]["kind"]
        found |= {kind["const"]} if "const" in kind else set(kind["enum"])
    return found


def test_a_line_is_sent_as_written_with_its_number_and_kind():
    text = '{"kind": "notice", "text": "café"}'
    data = Line(7, "notice", text).encoded()
    assert data == f"id: 7\nevent: notice\ndata: {text}\n\n".encode()
    assert parse(data) == {"id": 7, "event": "notice", "data": json.loads(text)}


def test_a_runner_event_carries_no_id():
    assert (
        encode({"kind": "gap", "missed": 3}) == b'event: gap\ndata: {"kind":"gap","missed":3}\n\n'
    )


def test_the_runners_kinds_are_in_no_commands_union_and_the_per_document_ones_are():
    sync, enrich = _kinds_of("corpus/sync.schema.json"), _kinds_of("enrich.schema.json")
    assert _kinds_of("webapp/job-event.schema.json") == RUNNER_KINDS
    assert not RUNNER_KINDS & (sync | enrich)
    assert _jobs_buffer.PER_DOCUMENT <= sync | enrich
    assert _jobs_buffer.PINNED <= sync & enrich


def test_lines_above_a_number_come_back_in_order_from_every_part():
    buffer = Buffer()
    lines = [_line(n, kind) for n, kind in enumerate(SEQUENCE, 1)]
    for line in lines:
        buffer.add(line)
    assert buffer.after(0) == (0, lines)
    missed, held = buffer.after(3)
    assert missed == 0 and [line.n for line in held] == [4, 5, 6]


def test_the_oldest_general_lines_go_first_and_count_as_missed_but_pinned_ones_stay():
    buffer = Buffer(lines=2, size=10**6)
    for n, kind in enumerate(["start", "notice", "stale", "notice", "pruned"], 1):
        buffer.add(_line(n, kind))
    missed, held = buffer.after(0)
    assert missed == 2 and [line.n for line in held] == [1, 4, 5]
    assert buffer.after(2) == (1, held[1:])
    assert buffer.after(3)[0] == 0


def test_the_size_bound_drops_lines_too():
    buffer = Buffer(lines=100, size=50)
    for n in range(1, 4):
        buffer.add(_line(n, "notice", "x" * 30))
    assert buffer.after(0)[0] == 2


def test_only_the_last_per_document_lines_are_held_and_none_is_missed():
    buffer = Buffer()
    for n in range(1, _jobs_buffer.KEPT_DOCUMENTS + 11):
        buffer.add(_line(n, "progress"))
    missed, held = buffer.after(0)
    assert missed == 0
    assert [line.n for line in held] == list(range(11, _jobs_buffer.KEPT_DOCUMENTS + 11))


def test_a_reader_gets_what_was_put_then_its_end():
    async def go():
        reader = Reader()
        reader.load(b"a")
        reader.put(b"b")
        reader.close(b"c")
        reader.put(b"after")
        reader.close(b"again")
        return [await reader.get() for _ in range(4)]

    assert asyncio.run(go()) == [b"a", b"b", b"c", None]


def test_a_reader_too_far_behind_is_cut_off_with_closed_slow(monkeypatch):
    monkeypatch.setattr(_jobs_buffer, "SLOW", 3)

    async def go():
        reader = Reader()
        for each in (b"replayed", b"1", b"2", b"3", b"4", b"5"):
            if each == b"replayed":
                reader.load(each)
            else:
                reader.put(each)
        found = []
        while (data := await reader.get()) is not None:
            found.append(data)
        return reader, found

    reader, found = asyncio.run(go())
    assert reader.cut
    assert found[:4] == [b"replayed", b"1", b"2", b"3"]
    assert parse(found[-1])["data"] == {"kind": "closed", "why": "slow"}
    assert len(found) == 5
