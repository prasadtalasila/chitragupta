"""One reading's state, and what a command line says of it. Pure."""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from chitragupta.core.policy import lines, reading, rows, sequence, spelling
from chitragupta.core.policy.actions import Layout

VERB = "review reader"
REFUSED = "the command that saves findings failed."
MAX_WHY = 300
_EXIT = re.compile(r"Exit code \d+")
# "Nothing was saved" is said before it.
_SAID = re.compile(r"(?:, so nothing was|[.] Nothing was) .*")


@dataclass
class Reader:
    # The command that began it or, while `saving`, the one that saves.
    call: str
    saving: bool = False
    # That command has answered.
    answered: bool = False
    # Its command stood alone on the line, so what was printed is that command's.
    alone: bool = True
    since: str = ""
    # Why it saved nothing so far; it may still mend its hand-over.
    why: str = ""
    # Its write of the hand-over was heard.
    wrote: bool = False
    # A harness's list of background work named it.
    listed: bool = False
    done: bool = False
    gone: bool = False


@dataclass
class Reading:
    draft: str
    card: str
    id: str
    started: str
    # By agent: None is the conversation itself.
    readers: dict[str | None, Reader] = field(default_factory=dict)
    stopping: bool = False
    # The request is over, for this reason; empty when it ended by itself.
    over: str | None = None
    # What it left waiting goes, though nobody cancelled it.
    drops: bool = False
    # Saving began while the page could show it.
    shown: bool = False
    working: bool = False
    told: str = ""

    @property
    def state(self) -> str:
        if self.stopping:
            return "stopping"
        return "saving" if any(each.saving for each in self.readers.values()) else "reading"

    @property
    def ended(self) -> bool:
        readers = self.readers.values()
        return self.over is not None or all(each.done or each.gone for each in readers)

    def event(self, says: str | None = None, left: int | None = None) -> dict:
        shown = {name: getattr(self, name) for name in ("id", "draft", "card", "started")}
        state = {"state": self.told, "says": says, "open": left}
        return {"kind": "reading", "agent": None, **shown, **state}


def heard(line: str, layout: Layout) -> Iterator[reading.Asked]:
    """Each reading a line of plain commands begins or saves."""
    for part in sequence.split(line) or (line,):
        words = lines.command(spelling.untrailed(part) or part)
        entry = lines.entry(words) if words else None
        if words and entry and rows.ENTRIES[entry] == VERB:
            found = reading.asked(words[len(entry) :], layout)
            if found is not None:
                yield found


def reason_of(output: str) -> str:
    said = (line.strip().removeprefix("[error] ") for line in output.splitlines())
    # Claude Code puts the exit code first.
    first = next((line for line in said if line and not _EXIT.fullmatch(line)), REFUSED)
    return _SAID.sub(".", first)[:MAX_WHY]
