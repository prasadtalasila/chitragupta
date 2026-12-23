"""The search helper's own process: one semantic search after another, with the models kept. Nothing
here may import `chitragupta.core` at module level: the root is fixed by the first import. Pickle
crosses only the pipes between the server and the child it started.
"""

import importlib
import os
import pickle
import struct
import sys
from typing import IO, Any

from chitragupta.webapp._spare_worker import answer_of, encoded

_LENGTH = struct.Struct(">I")


def _packed(data: bytes) -> bytes:
    return _LENGTH.pack(len(data)) + data


def framed(value: Any) -> bytes:
    return _packed(pickle.dumps(value))


def read_frame(reader: IO[bytes]) -> Any | None:
    """None when the other end closed, part way through a frame too."""
    head = reader.read(_LENGTH.size)
    if len(head) < _LENGTH.size:
        return None
    (size,) = _LENGTH.unpack(head)
    data = reader.read(size)
    return pickle.loads(data) if len(data) == size else None


def serve(reader: IO[bytes], writer: IO[bytes]) -> None:
    while (kwargs := read_frame(reader)) is not None:
        importlib.import_module("chitragupta.core.corpus.enrich.embed_index").reopen()
        answer = answer_of("chitragupta.core.draft.query", "build_query_run", kwargs)
        writer.write(_packed(encoded(answer)))
        writer.flush()


def main() -> None:
    # The answers own fd 1; a library's own print goes to stderr instead.
    channel = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    with channel:
        serve(sys.stdin.buffer, channel)
