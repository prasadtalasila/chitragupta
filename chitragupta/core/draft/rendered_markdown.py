"""A rendered Markdown file as a reader should see it: the draft's `math.md`
spans and marked blocks turned into `$...$`, as a pdf or tex render turns
them, since the md render keeps them ASCII on purpose."""

from pathlib import Path

from chitragupta.core.draft.render_output import _math


def with_math(draft: Path, text: str) -> str:
    return _math.substitute(text, _math.load_mapping(draft))
