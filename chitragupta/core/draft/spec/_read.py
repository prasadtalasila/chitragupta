"""Read a book's outline, and refuse one that does not parse. Its own module so `_align.py` and
`_seed.py` can reach it without a cycle through `_commands.py`.
"""

from pathlib import Path
from typing import NoReturn

from chitragupta.core.progname import prog_for
from chitragupta.core import overlay
from chitragupta.core.draft.spec import SpecError, parse, spec_path
from chitragupta.core.refusals import Conflict


class SpecProblems(Conflict):
    def __init__(self, problems: list[str], path: Path) -> None:
        lines = [f"[spec] {problem}" for problem in problems]
        super().__init__("\n".join([*lines, f"{len(problems)} problem(s) in {path}."]))
        self.problems = list(problems)


def read_spec(book: Path) -> tuple[str, dict]:
    path = spec_path(book)
    if not overlay.is_file(path):
        raise SpecError(
            f"No spec at {path}. Write one with `{prog_for('draft')} spec init {book}`."
        )
    text = overlay.read(path)
    return text, parse(text)


def report_problems(parsed: dict, book: Path) -> NoReturn:
    raise SpecProblems(parsed["problems"], spec_path(book))


def read_parsed(book: Path) -> tuple[str, dict]:
    text, parsed = read_spec(book)
    if parsed["problems"]:
        report_problems(parsed, book)
    return text, parsed
