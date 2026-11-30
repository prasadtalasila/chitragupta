"""A split `dossier` read's output as `(stream, text)` pairs, written one
pair per write so stdout and stderr keep the order the prints had."""

import sys
from collections.abc import Iterable

Line = tuple[str, str]


def out(text: str) -> Line:
    return ("stdout", text)


def err(text: str) -> Line:
    return ("stderr", text)


def stdout_of(lines: Iterable[Line]) -> str:
    return "".join(text for stream, text in lines if stream == "stdout")


def write(lines: Iterable[Line]) -> None:
    for stream, text in lines:
        # Looked up per write, not bound at import: tests swap them.
        (sys.stdout if stream == "stdout" else sys.stderr).write(text)
