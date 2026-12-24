"""A session's bound draft: one tab per draft, the bind snapshot taken before the scope widens, the
gate watch, and the rollback to the snapshot. Only a person's answer or choice reaches `bind`;
nothing the agent sends does.
"""

import asyncio
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from chitragupta.core.draft.dossier import _rollback
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent import draft_watch
from chitragupta.webapp.agent.draft_watch import DraftWatch
from chitragupta.webapp.agent.events import Binding, GateOutcome, Trigger
from chitragupta.webapp.agent.replies import RolledBack
from chitragupta.webapp.agent.scope_files import ScopeFile

Run = Callable[..., Awaitable[Any]]
Publish = Callable[[dict], object]


class DraftHeld(RuntimeError):
    pass


class NothingToRollBack(LookupError):
    pass


async def inline(fn: Callable[..., Any], /, *args: Any) -> Any:
    return fn(*args)


# One file under two spellings is one draft: `./`, an absolute path, and another case where the
# file system folds it, which `normcase` knows only on Windows and `samefile` on any.
def same_draft(root: Path, one: str, other: str) -> bool:
    first, second = root / one, root / other
    if os.path.normcase(os.path.realpath(first)) == os.path.normcase(os.path.realpath(second)):
        return True
    try:
        return os.path.samefile(first, second)
    except OSError:
        return False


class Locks:
    """Which session holds each draft, so two tabs never write one."""

    def __init__(self, root: Path = Path()) -> None:
        self._root = root
        self._held: dict[str, object] = {}

    def take(self, draft: str, owner: object) -> None:
        for held, holder in self._held.items():
            if holder is not owner and same_draft(self._root, held, draft):
                raise DraftHeld(draft)
        self._held[draft] = owner

    def release(self, owner: object, keep: str | None = None) -> None:
        for draft in [d for d, held in self._held.items() if held is owner and d != keep]:
            del self._held[draft]


@dataclass
class _Bound:
    draft: str
    # The bind snapshot's label and directory, or None for a new draft.
    label: str | None
    snapshot: str | None
    gate: Literal["pass", "fail", "unchecked"] = "unchecked"


class Binder:
    def __init__(
        self,
        scope_file: ScopeFile,
        layout: Layout,
        locks: Locks,
        run: Run = inline,
        watch: Callable[..., DraftWatch] = DraftWatch,
    ) -> None:
        self._scope_file, self._layout, self._locks = scope_file, layout, locks
        self._run, self._watch_of = run, watch
        self._bound: _Bound | None = None
        self._watch: DraftWatch | None = None
        self._snapshots: dict[str, tuple[str | None, str | None]] = {}
        self.publish: Publish = lambda _event: None
        self._binding = asyncio.Lock()

    def state(self) -> Binding | None:
        bound = self._bound
        if bound is None:
            return None
        new = bound.label is None
        return Binding(draft=bound.draft, new=new, snapshot=bound.snapshot, gate=bound.gate)

    async def bind(self, draft: str | None) -> None:
        """Binds `draft`, or returns to `read` for None. A refusal changes nothing."""
        async with self._binding:
            if draft is None:
                self._scope_file.bind(None)
                await self.release()
                return
            # Reserved before any await, so two tabs cannot both pass.
            held = self._bound is not None and self._bound.draft == draft
            self._locks.take(draft, self)
            try:
                snapshot = await self._snapshot(draft)
                self._scope_file.bind(draft)
            except BaseException:
                if not held:
                    self._locks.release(self, keep=self._bound and self._bound.draft)
                raise
            await self._stop_watch()
            self._locks.release(self, keep=draft)
            self._bound = _Bound(draft, *snapshot)
            self._start(draft, "bind")

    async def release(self) -> None:
        self._locks.release(self)
        self._bound = None
        await self._stop_watch()

    async def _stop_watch(self) -> None:
        watch, self._watch = self._watch, None
        if watch is not None:
            await watch.stop()

    def forget(self) -> None:
        self._snapshots.clear()

    def boundary(self, trigger: Trigger, call: str | None = None) -> None:
        if self._watch is not None:
            self._watch.check(trigger, call)

    # Under the bind lock: a choice made meanwhile would free the draft
    # this still writes, and its watch would outlive the binding.
    async def rollback(self) -> RolledBack:
        async with self._binding:
            bound = self._bound
            if bound is None or bound.label is None or bound.snapshot is None:
                raise NothingToRollBack
            found = await self._run(_rollback.rollback, self._path(bound.draft), bound.label)
            self._start(bound.draft, "rollback")
        return RolledBack(
            draft=bound.draft,
            restored_from=bound.snapshot,
            saved_as=found["snapshot"],
            restored=found["restored"],
            left=found["left"],
        )

    def _path(self, draft: str) -> Path:
        return self._layout.root / draft

    async def _snapshot(self, draft: str) -> tuple[str | None, str | None]:
        # One per draft per conversation: binding it again reuses the first.
        if draft not in self._snapshots:
            path = self._path(draft)
            if not path.is_file():
                self._snapshots[draft] = (None, None)
            else:
                taken = await self._run(_rollback.take_bind_snapshot, path)
                self._snapshots[draft] = (taken.label, taken.path.name)
        return self._snapshots[draft]

    def _start(self, draft: str, trigger: Trigger) -> None:
        if self._watch is None:
            path = self._path(draft)
            self._watch = self._watch_of(path, lambda: self._gate(draft), self._report)
        self._watch.start(trigger)

    async def _gate(self, draft: str) -> GateOutcome:
        return await self._run(draft_watch.gate, self._layout.root, draft)

    def _report(self, trigger: Trigger, call: str | None, outcome: GateOutcome) -> None:
        bound = self._bound
        if bound is None:
            return
        bound.gate = "pass" if outcome["ok"] else "fail"
        event = {"kind": "gate", "agent": None, "draft": bound.draft, "trigger": trigger}
        self.publish({**event, "call": call, **outcome})
