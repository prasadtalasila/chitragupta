"""Carrying a section or a run of blocks from one Markdown draft to
another, with what it depends on (plans/carry-between-drafts.md)."""

from dataclasses import dataclass, fields
from typing import TypedDict

from chitragupta.core.refusals import Refusal, UsageRefused

CARRIES_DIR = "carries"

# Each choice's flag and its answers, the first the default: every default
# is the one that neither overwrites nor deletes.
ANSWERS: dict[str, tuple[str, ...]] = {
    "on_clash": ("rename", "reuse", "omit"),
    "on_ref": ("bring", "cut", "leave"),
    "on_left_ref": ("keep", "cut", "refuse"),
    "on_duplicate_figure": ("drop", "keep"),
    "on_math_conflict": ("target", "skip"),
}


class CarryRefused(Refusal):
    """A carry that cannot be made as asked; nothing was written."""


class Choice(TypedDict):
    """A choice the carry met, the answer it took, and the flag that changes it."""

    choice: str
    subject: str
    taken: str
    default: bool
    flag: str
    others: list[str]


@dataclass(frozen=True)
class Answers:
    on_clash: str = "rename"
    on_ref: str = "bring"
    on_left_ref: str = "keep"
    on_duplicate_figure: str = "drop"
    on_math_conflict: str = "target"
    # The webapp's per-block ticks: a brought block's name, as `markers.named`
    # gives it, and its own `on_ref` answer over the one above.
    refs: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        named = [(found.name, getattr(self, found.name)) for found in fields(self)]
        for name, held in [*named[:-1], *(("on_ref", answer) for _, answer in self.refs)]:
            if held not in ANSWERS[name]:
                flag = "--" + name.replace("_", "-")
                raise UsageRefused(f"{flag} takes one of {', '.join(ANSWERS[name])}, not {held!r}.")

    def on_ref_for(self, subject: str) -> str:
        return dict(self.refs).get(subject, self.on_ref)


def chose(name: str, choice: str, subject: str, taken: str) -> Choice:
    answers = ANSWERS[name]
    return Choice(
        choice=choice,
        subject=subject,
        taken=taken,
        default=taken == answers[0],
        flag="--" + name.replace("_", "-"),
        others=[answer for answer in answers if answer != taken],
    )
