"""Read a book's outline, and refuse one that does not parse.

Its own module so `_align.py` and `_seed.py` can reach it without
importing `_commands.py`; a plain dependency instead of function-level
imports to break the cycle.
"""

from pathlib import Path
from typing import NoReturn

from chitragupta.core.draft.spec import SpecError, parse, spec_path
from chitragupta.core.refusals import Conflict


class SpecProblems(Conflict):
    """An outline that does not parse: every problem, then their count."""

    def __init__(self, problems: list[str], path: Path) -> None:
        lines = [f"[spec] {problem}" for problem in problems]
        super().__init__("\n".join([*lines, f"{len(problems)} problem(s) in {path}."]))
        self.problems = list(problems)


def read_spec(book: Path) -> tuple[str, dict]:
    path = spec_path(book)
    if not path.is_file():
        raise SpecError(
            f"No spec at {path}. Write one with `python -m chitragupta.draft spec init {book}`."
        )
    text = path.read_text(encoding="utf-8")
    return text, parse(text)


def report_problems(parsed: dict, book: Path) -> NoReturn:
    raise SpecProblems(parsed["problems"], spec_path(book))


def read_parsed(book: Path) -> tuple[str, dict]:
    """`read_spec`, refusing an outline with any problem."""
    text, parsed = read_spec(book)
    if parsed["problems"]:
        report_problems(parsed, book)
    return text, parsed
