import asyncio

import pytest

from chitragupta.webapp.agent import _pipes

LONG = b"x" * 30


def _lines(*parts):
    async def body():
        stream = asyncio.StreamReader(limit=16)
        found = []

        async def read():
            while (line := await _pipes.line(stream)) != b"":
                found.append(line)

        reading = asyncio.create_task(read())
        for part in parts:
            stream.feed_data(part)
            await asyncio.sleep(0)
            await asyncio.sleep(0)
        stream.feed_eof()
        await reading
        return found

    return asyncio.run(body())


@pytest.mark.parametrize(
    "parts",
    [
        (LONG + b"\nnext\n",),
        (LONG, b"\nnext\n"),
        (LONG, LONG, b"rest\nnext\n"),
        (LONG, b"rest", b"\nnext\n"),
    ],
)
def test_a_line_past_the_limit_is_skipped_whole_however_it_arrives(parts):
    assert _lines(*parts) == [None, b"next\n"]


def test_a_line_past_the_limit_that_the_end_cuts_off_is_skipped_too():
    assert _lines(b"one\n", LONG) == [b"one\n", None]


def test_a_last_line_with_no_newline_is_read():
    assert _lines(b"one\ntw", b"o") == [b"one\n", b"two"]
