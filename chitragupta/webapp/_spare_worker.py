"""One slow read in a fresh process (#1403). The server starts it before a
read needs it; it imports the slow builders, runs the one call it is sent
and exits, so no memo outlives the call. Nothing here may import
`chitragupta.core` at module level: the root is fixed by the first import.
Pickle crosses only the pipes between the server and a child it started."""

import importlib
import os
import pickle
import sys
from collections.abc import Sequence
from typing import IO, Any

UNPICKLABLE = "The read's answer could not be sent back to the webapp: {error}"


def raised(exc: BaseException) -> tuple[str, Any]:
    # By parts, never the instance: a refusal whose __init__ takes other
    # arguments (spec's, registry's) would not unpickle in the parent.
    kind = type(exc)
    return "raised", (kind.__module__, kind.__qualname__, exc.args, vars(exc))


def answer_of(module: str, name: str, kwargs: dict[str, Any]) -> tuple[str, Any]:
    try:
        return "ok", getattr(importlib.import_module(module), name)(**kwargs)
    except Exception as exc:  # noqa: BLE001 - the parent raises it as the route's own
        return raised(exc)


def encoded(answer: tuple[str, Any]) -> bytes:
    try:
        return pickle.dumps(answer)
    except Exception as exc:  # noqa: BLE001 - any value a builder returned
        return pickle.dumps(raised(RuntimeError(UNPICKLABLE.format(error=exc))))


def serve(warm: Sequence[str], reader: IO[bytes], writer: IO[bytes]) -> None:
    for module in warm:
        importlib.import_module(module)
    try:
        module, name, kwargs = pickle.load(reader)
    except EOFError:
        return
    writer.write(encoded(answer_of(module, name, kwargs)))
    writer.flush()


def main(argv: Sequence[str]) -> None:
    # The answer owns fd 1; a builder's own print goes to stderr instead.
    channel = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    with channel:
        serve(argv, sys.stdin.buffer, channel)


if __name__ == "__main__":
    main(sys.argv[1:])
