"""The line a note written for one citekey is answered with."""

from typing import TypedDict


class Written(TypedDict):
    path: str


def written_line(payload: Written) -> str:
    return f"wrote {payload['path']}\n"
