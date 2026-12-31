"""An agent's start and its stop, which may overlap when the person leaves at once."""

import asyncio

from chitragupta.webapp.agent.adapter import Adapter


class Launch:
    def __init__(self) -> None:
        self._over = asyncio.Event()

    async def start(self, adapter: Adapter, resume: str | None) -> None:
        over = self._over = asyncio.Event()
        try:
            await adapter.start(resume)
        finally:
            over.set()

    async def stop(self, adapter: Adapter) -> None:
        """Returns once no process runs: an adapter still starting one had none to stop."""
        await adapter.stop()
        if not self._over.is_set():
            await self._over.wait()
            await adapter.stop()
