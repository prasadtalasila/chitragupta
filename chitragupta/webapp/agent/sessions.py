"""Every tab's session. A tab's stream closing starts a grace period: a reload re-attaches within it
and keeps the process, a closed tab does not and its process stops. Every process stops with the
server.
"""

import asyncio
import contextlib
import functools
import posixpath
from collections.abc import Awaitable, Callable
from typing import Any

from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent.draft_binding import Binder, Locks, Run, inline, same_draft
from chitragupta.webapp.agent.draft_watch import DraftWatch
from chitragupta.webapp.agent.scope_files import ScopeDirectory, ScopeFile
from chitragupta.webapp.agent.session import Session, Spawn, Subscriber

GRACE = 30.0

Sleep = Callable[[float], Awaitable[object]]


class NoSession(LookupError):
    pass


class Stopping(RuntimeError):
    pass


class Sessions:
    def __init__(
        self,
        spawn: Spawn,
        directory: ScopeDirectory,
        layout: Layout,
        *,
        grace: float = GRACE,
        sleep: Sleep = asyncio.sleep,
        on_stop: Callable[[], object] | None = None,
    ) -> None:
        self._spawn, self._directory, self._layout = spawn, directory, layout
        self._grace, self._sleep, self._on_stop = grace, sleep, on_stop
        self._tabs: dict[str, Session] = {}
        self._timers: dict[str, asyncio.Task] = {}
        self._all: list[Session] = []
        self._locks = Locks(layout.root)
        self.stopping = False
        # The app sets it to submit to its one core executor.
        self.run: Run = inline

    async def attach(self, tab: str, resume: str | None = None, after: int = 0) -> Subscriber:
        if self.stopping:
            raise Stopping
        timer = self._timers.pop(tab, None)
        if timer is not None:
            timer.cancel()
        session = self._tabs.get(tab)
        if session is None:
            scope_file = self._directory.new_file()
            session = Session(
                self._spawn, scope_file, self._layout, self._binder(scope_file), self._submit
            )
            self._tabs[tab] = session
            self._all.append(session)
            await session.start(resume)
        return session.attach(after)

    def _binder(self, scope_file: ScopeFile) -> Binder:
        watch = functools.partial(DraftWatch, sleep=self._sleep)
        return Binder(scope_file, self._layout, self._locks, self._submit, watch)

    # Read at each call: the app sets `run` after the sessions exist.
    async def _submit(self, fn: Callable[..., Any], /, *args: Any) -> Any:
        return await self.run(fn, *args)

    def session(self, tab: str) -> Session:
        found = self._tabs.get(tab)
        if found is None:
            raise NoSession(tab)
        return found

    # `path` is a draft, or a `figures/` folder, which every draft beside it shares.
    def bound_to(self, path: str) -> list[Session]:
        held = [(session, session.binder.state()) for session in self._all]
        return [s for s, bound in held if bound and self._holds(bound["draft"], path)]

    def _holds(self, draft: str, path: str) -> bool:
        figures = posixpath.join(posixpath.dirname(draft), "figures")
        return any(same_draft(self._layout.root, mine, path) for mine in (draft, figures))

    def detached(self, tab: str, subscriber: Subscriber) -> None:
        session = self._tabs.get(tab)
        if self.stopping or session is None or session.subscriber is not subscriber:
            return
        session.subscriber = None
        self._timers[tab] = asyncio.create_task(self._expire(tab, session))

    async def _expire(self, tab: str, session: Session) -> None:
        await self._sleep(self._grace)
        self._timers.pop(tab, None)
        if self._tabs.get(tab) is session:
            del self._tabs[tab]
        await self._close(session)

    async def _close(self, session: Session, why: str | None = None) -> None:
        await session.close(why)
        with contextlib.suppress(ValueError):
            self._all.remove(session)

    async def stop_all(self) -> None:
        """The server's `on_stopping` callback: every pending approval is denied, every process
        stops.
        """
        self.stopping = True
        for timer in self._timers.values():
            timer.cancel()
        self._timers.clear()
        closing = [*self._all]
        self._tabs.clear()
        await asyncio.gather(
            *(self._close(s, "server_stopping") for s in closing), return_exceptions=True
        )
        if self._on_stop is not None:
            self._on_stop()

    def kill_all(self) -> None:
        for session in self._all:
            session.adapter.kill()
