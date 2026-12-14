"""Who wrote each word: a label carried through every snapshot in order.

A step between two consecutive states is an agent run's only when it ends
at that run's `agent-run` end checkpoint and the state just before is a run
start (an `agent-run` start, or a `mark-revision` taken inside a harness
session). Every other step is the person's, unknown origin included: the
report never credits an agent with words it cannot show the agent wrote.
"""

from dataclasses import dataclass, field
from difflib import SequenceMatcher

from chitragupta.core.review._retention_words import Word, headings, section_at, words

PERSON = None


@dataclass(frozen=True)
class Origin:
    run: str
    section: str


@dataclass
class State:
    text: str
    fingerprint: str
    step: str | None
    is_tex: bool
    words: list[Word] = field(init=False)

    def __post_init__(self) -> None:
        self.words = words(self.text, self.is_tex)


@dataclass
class Attributed:
    labels: list[Origin | None]
    written: dict[Origin, int]


def _inserted(state: State, positions: range, step: str) -> list[Origin]:
    marks = headings(state.text, state.is_tex)
    return [Origin(step, section_at(marks, state.words[i].start)) for i in positions]


def _next(old: State, labels: list, new: State, written: dict[Origin, int]) -> list:
    matcher = SequenceMatcher(
        None, [w.text for w in old.words], [w.text for w in new.words], autojunk=False
    )
    out: list[Origin | None] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            out += labels[i1:i2]
        elif new.step is PERSON:
            out += [PERSON] * (j2 - j1)
        else:
            made = _inserted(new, range(j1, j2), new.step)
            for origin in made:
                written[origin] = written.get(origin, 0) + 1
            out += made
    return out


def attribute(states: list[State]) -> Attributed:
    """Labels for the last state's words, and every run's written counts."""
    seen: dict[str, list] = {}
    labels: list[Origin | None] = []
    written: dict[Origin, int] = {}
    previous = State("", "", PERSON, False)
    for state in states:
        # A person's step back to an earlier text is a rollback: that text's labels return.
        restored = state.step is PERSON and state.fingerprint != previous.fingerprint
        if restored and state.fingerprint in seen:
            labels = list(seen[state.fingerprint])
        else:
            labels = _next(previous, labels, state, written)
        seen[state.fingerprint] = labels
        previous = state
    return Attributed(labels, written)
