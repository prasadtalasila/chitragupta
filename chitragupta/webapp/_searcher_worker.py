"""The search helper's own process: one semantic search after another, with the models kept. Nothing
here may import `chitragupta.core` at module level: the root is fixed by the first import. Pickle
crosses only the pipes between the server and the child it started.
"""

import importlib
import os
import queue
import sys
import threading
from collections.abc import Callable
from typing import IO, Any

from chitragupta.webapp._spare_worker import (
    ORPHANED,
    answer_of,
    encoded,
    packed,
    quiet_interrupt,
    read_frame,
)

READER = "chitragupta-searcher-read"


def _read(
    reader: IO[bytes],
    asked: "queue.SimpleQueue[Any]",
    unanswered: threading.Semaphore,
    leave: Callable[[int], object],
) -> None:
    # The only reader of the input: a second one would take a request's bytes. The server sends a
    # request only after it read the last answer, so input that ends with one unanswered means it
    # died.
    while (kwargs := read_frame(reader)) is not None:
        unanswered.release()
        asked.put(kwargs)
    if unanswered.acquire(blocking=False):
        unanswered.release()
        leave(ORPHANED)
    asked.put(None)


def serve(reader: IO[bytes], writer: IO[bytes], leave: Callable[[int], object] = os._exit) -> None:
    asked: "queue.SimpleQueue[Any]" = queue.SimpleQueue()
    unanswered = threading.Semaphore(0)
    watch = (reader, asked, unanswered, leave)
    threading.Thread(target=_read, args=watch, name=READER, daemon=True).start()
    while (kwargs := asked.get()) is not None:
        importlib.import_module("chitragupta.core.corpus.enrich.embed_index").reopen()
        found = answer_of("chitragupta.core.draft.query", "build_query_run", kwargs)
        answer = packed(encoded(found))
        # Before the write: the server may read the answer and close the input before it returns.
        unanswered.acquire()  # pylint: disable=consider-using-with
        writer.write(answer)
        writer.flush()


def main() -> None:
    # The answers own fd 1; a library's own print goes to stderr instead.
    channel = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    with channel:
        with quiet_interrupt():
            serve(sys.stdin.buffer, channel)
