"""The assistant's text parts, each given once: as deltas, or whole when none was streamed."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from chitragupta.webapp.agent import _opencode_items as it
from chitragupta.webapp.agent.adapter import mapping


@dataclass
class Texts:
    # The ids of the assistant's messages: a person's own text is never repeated.
    assistant: set[str] = field(default_factory=set)
    open: set[str] = field(default_factory=set)
    streamed: set[str] = field(default_factory=set)

    def delta(self, props: Mapping) -> str | None:
        part = it.as_text(props.get("partID"))
        if props.get("field") != "text" or part not in self.open:
            return None
        self.streamed.add(part)
        return it.as_text(props.get("delta"))

    def whole(self, part: Mapping) -> str | None:
        if part.get("type") != "text" or part.get("synthetic"):
            return None
        if it.as_text(part.get("messageID")) not in self.assistant:
            return None
        name = it.as_text(part.get("id"))
        self.open.add(name)
        if not mapping(part.get("time")).get("end"):
            return None
        self.open.discard(name)
        if name in self.streamed:
            self.streamed.discard(name)
            return None
        return it.as_text(part.get("text")) or None
