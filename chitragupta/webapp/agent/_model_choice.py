"""One conversation's model and effort: what the agent offers, what the
person chose, and what the agent says it runs."""

import asyncio
import logging
from collections.abc import Callable

from chitragupta.webapp.agent._session_kit import Busy, ChoiceFixed, NotListed
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.events import NO_CHOICE, Choice, ModelOption

log = logging.getLogger(__name__)

LIST_WAIT = 10.0


def _offered(options: list[ModelOption], choice: Choice) -> bool:
    found = next((option for option in options if option["id"] == choice["model"]), None)
    return found is not None and choice["effort"] in (None, *found["efforts"])


class ModelChoice:
    def __init__(self, listed: Callable[[], object]) -> None:
        self._listed = listed
        self._listing: asyncio.Task | None = None
        self.options: list[ModelOption] = []
        self.choice: Choice = NO_CHOICE
        self.running: str | None = None

    def begin(self, adapter: Adapter) -> None:
        self.choice, self.running = NO_CHOICE, None
        self._listing = asyncio.create_task(self._list(adapter))

    async def _list(self, adapter: Adapter) -> None:
        try:
            self.options = await adapter.models()
        # Only the choice is lost: a prompt that names none still runs.
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("listing the agent's models failed (%s)", type(exc).__name__)
        self._listed()

    def retry(self, adapter: Adapter) -> None:
        """Lists again when the agent gave no list, as after a crash at its start."""
        if not self.options and self._listing is not None and self._listing.done():
            self._listing = asyncio.create_task(self._list(adapter))

    def end(self) -> None:
        if self._listing is not None:
            self._listing.cancel()

    async def settle(self, adapter: Adapter, choice: Choice, *, started: bool) -> None:
        """Gives the agent `choice`; no agent refuses a bad effort itself, so
        one it does not list is refused here."""
        if choice == self.choice:
            return
        if started:
            raise ChoiceFixed
        # Kept here: a new conversation meanwhile replaces it.
        listing = self._listing
        if listing is not None:
            await asyncio.wait({listing}, timeout=LIST_WAIT)
            if listing.cancelled():
                raise Busy
        if not _offered(self.options, choice):
            raise NotListed
        self.running = None
        await adapter.choose(choice)
        self.choice = choice

    def reported(self, model: str) -> bool:
        changed, self.running = model != self.running, model
        return changed

    def event(self, *, fixed: bool) -> dict | None:
        if not self.options:
            return None
        return {
            "kind": "models",
            "agent": None,
            "options": self.options,
            "choice": self.choice,
            "fixed": fixed,
            "running": self.running,
        }
