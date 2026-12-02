"""Which Codex calls the webapp judged, and how. A command or patch that
outputs or completes with no request, while its request waits, or after
it was declined, ran unjudged and trips. Keyed by thread and item, and
forgotten with the process and at the end of its thread's turn."""

from dataclasses import dataclass, field

PENDING, ACCEPTED, DECLINED = "pending", "accepted", "declined"

Key = tuple[str, str]


@dataclass
class Calls:
    verdicts: dict[Key, str] = field(default_factory=dict)
    tripped: set[Key] = field(default_factory=set)

    def ask(self, key: Key) -> None:
        if key[1]:
            self.verdicts[key] = PENDING

    def answer(self, key: Key, allow: bool) -> None:
        if key[1] and key in self.verdicts:
            self.verdicts[key] = ACCEPTED if allow else DECLINED

    def decline(self, key: Key) -> None:
        if key[1]:
            self.verdicts[key] = DECLINED

    def may_output(self, key: Key) -> bool:
        return bool(key[1]) and self.verdicts.get(key) == ACCEPTED

    def finished(self, key: Key, status: object) -> bool:
        """Whether a call that completed with `status` ran as judged."""
        verdict = self.verdicts.pop(key, None) if key[1] else None
        return verdict == ACCEPTED or (verdict == DECLINED and status == "declined")

    # An empty id is never remembered, so every such call trips.
    def first_trip(self, key: Key) -> bool:
        if not key[1]:
            return True
        if key in self.tripped:
            return False
        self.tripped.add(key)
        return True

    def end_turn(self, thread: str) -> None:
        self.verdicts = {k: v for k, v in self.verdicts.items() if k[0] != thread}
        self.tripped = {k for k in self.tripped if k[0] != thread}

    def forget(self) -> None:
        self.verdicts.clear()
        self.tripped.clear()
