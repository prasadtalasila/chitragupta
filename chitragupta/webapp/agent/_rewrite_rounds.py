"""One round of a rewrite: the words selected, what is asked about them, and the checked reply. Each
function reads the draft again, on the core executor.
"""

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft import quotes
from chitragupta.core.refusals import NotFound
from chitragupta.core.review._claim_span import span_at
from chitragupta.core.review._rewrite_place import Selected, again
from chitragupta.core.review.feedback import FeedbackPlace, _read
from chitragupta.core.review.rewrite import Ask, Rewritten, _place, prompt_of, reply_of
from chitragupta.webapp._paths import DRAFTS, confined, unlinked

FIRST_WORDS = 5


class NewRewrite(NamedTuple):
    draft: str
    action: str
    label: str
    # The label as the Agent pane says it.
    short: str
    instruction: str
    ground: bool
    selected: Selected


@dataclass
class Thread:
    id: str
    draft: str
    action: str
    label: str
    instruction: str
    ground: bool
    selected: Selected
    latest: Rewritten | None = None
    # Its latest round's last event, unnumbered.
    told: dict = field(default_factory=dict)


@dataclass
class Round:
    thread: Thread
    ask: Ask
    label: str
    prompt: str
    place: FeedbackPlace
    kept: tuple[int, int] | None
    turn: int = 0
    text: str = ""
    run: asyncio.Task | None = None

    def event(self, state: str, why: str | None, reply: Rewritten | None, run: object) -> dict:
        thread = self.thread
        return {
            "kind": "rewrite",
            "agent": None,
            "id": thread.id,
            "draft": thread.draft,
            "action": thread.action,
            "label": thread.label,
            "state": state,
            "asked": self.label,
            "selected": self.ask.selected.words,
            "place": self.place,
            "reply": reply,
            "kept": self.kept,
            "run": run,
            "why": why,
        }


def draft_at(draft: str) -> Path:
    """Looked at on every read: the draft may have become a link since."""
    path = confined(draft, "draft", DRAFTS)
    unlinked(path, "draft")
    if not Path(path).is_file():
        raise NotFound(f"No draft at {draft}.")
    return Path(path)


def named(short: str, words: str) -> str:
    held = words.split()
    more = "…" if len(held) > FIRST_WORDS else ""
    return f"{short} “{' '.join(held[:FIRST_WORDS])}{more}”"


def prepared(thread: Thread, label: str, refine: str | None) -> Round:
    path = draft_at(thread.draft)
    text = _read(path)[1]
    selected = again(path, text, thread.selected)
    latest = thread.latest["words"] if thread.latest else None
    ask = Ask(selected, thread.instruction, thread.ground, latest, refine)
    kept = _place(path, text, ask)[1]
    start, end = quotes.find(text, selected.quote)[0]
    span = span_at(text, start, end)
    place = FeedbackPlace(id=thread.id, line=span["from_line"], span=span, quote=selected.quote)
    sent = (len(kept.blocks), kept.total) if thread.ground else None
    return Round(thread, ask, label, prompt_of(path, ask), place, sent)


def checked_reply(asked: Round) -> Rewritten:
    return reply_of(draft_at(asked.thread.draft), asked.ask, asked.text)
