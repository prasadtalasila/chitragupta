"""Carrying a section or a run of blocks from one Markdown draft to
another, with what it depends on (plans/carry-between-drafts.md)."""

from typing import TypedDict

from chitragupta.core.refusals import Refusal

CARRIES_DIR = "carries"


class CarryRefused(Refusal):
    """A carry that cannot be made as asked; nothing was written."""


class Choice(TypedDict):
    """A choice the carry met, and the answer it took."""

    choice: str
    subject: str
    taken: str
