"""A split `dossier` read's output as `(stream, text)` pairs, written one
pair per write so stdout and stderr keep the order the prints had."""

from collections.abc import Iterable

Line = tuple[str, str]


def out(text: str) -> Line:
    return ("stdout", text)


def err(text: str) -> Line:
    return ("stderr", text)


def stdout_of(lines: Iterable[Line]) -> str:
    return "".join(text for stream, text in lines if stream == "stdout")


def write(lines: Iterable[Line]) -> None:
    from chitragupta.cli._run import stream

    for name, text in lines:
        stream(name).write(text)
