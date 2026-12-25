"""The search helper's own process: one semantic search after another, with the models kept. Nothing
here may import `chitragupta.core` at module level: the root is fixed by the first import. Pickle
crosses only the pipes between the server and the child it started.
"""

import importlib
import os
import sys
from typing import IO

from chitragupta.webapp._spare_worker import answer_of, encoded, packed, read_frame


def serve(reader: IO[bytes], writer: IO[bytes]) -> None:
    while (kwargs := read_frame(reader)) is not None:
        importlib.import_module("chitragupta.core.corpus.enrich.embed_index").reopen()
        answer = answer_of("chitragupta.core.draft.query", "build_query_run", kwargs)
        writer.write(packed(encoded(answer)))
        writer.flush()


def main() -> None:
    # The answers own fd 1; a library's own print goes to stderr instead.
    channel = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    with channel:
        serve(sys.stdin.buffer, channel)
