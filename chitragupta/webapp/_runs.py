"""What is in flight, by draft and route. It knows nothing of HTTP, so a run the server starts on
its own is seen like a clicked one.
"""

import threading
from collections.abc import Callable, Iterator

from chitragupta.core.refusals import Conflict

BUSY = (
    "This output is already being produced, so this request was dropped and did not run; "
    "the result will be on disk when the first one finishes."
)
OTHER_RUN = (
    "Another run of this check on this draft, with other options, is under way, so this request "
    "was dropped and did not run. Ask again once it has answered."
)


# The page tells it from any other conflict by `REASON`, never by the message.
class Dropped(Conflict):
    REASON = "busy"
    http_status = 503


class InFlight:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: dict[str, tuple[str, str, object]] = {}
        self._stops: dict[str, Callable[[], bool]] = {}

    def claim(
        self, key: str, draft: str, path: str, excludes: tuple[str, ...]
    ) -> Callable[[], None]:
        """Refused while `key` is held, or a route in `excludes` (`path` itself among them, where
        other options must wait) runs on the draft.
        """
        claimed = object()
        with self._lock:
            if key in self._held:
                raise Dropped(BUSY)
            running = [each for each in excludes if self._holds(each, draft)]
            if running:
                raise Dropped(OTHER_RUN if path in running else BUSY)
            self._held[key] = (path, draft, claimed)

        def release() -> None:
            with self._lock:
                if key in self._held and self._held[key][2] is claimed:
                    del self._held[key]
                    self._stops.pop(key, None)

        return release

    def stoppable(self, key: str, stop: Callable[[], bool]) -> None:
        """How to stop the run that holds `key`, until it is released."""
        with self._lock:
            self._stops[key] = stop

    def stop(self, draft: str, route: str) -> bool:
        """Stops what runs on the draft at `route` or under it; False when that was nothing."""
        with self._lock:
            found = [
                self._stops[key]
                for key, (path, held, _) in self._held.items()
                if held == draft and key in self._stops and f"{path}/".startswith(f"{route}/")
            ]
        # Outside the lock: a stopped waiting call releases its claim at once.
        return any([stop() for stop in found])  # pylint: disable=use-a-generator

    def holds(self, path: str, draft: str) -> bool:
        with self._lock:
            return self._holds(path, draft)

    # Only under the lock.
    def _holds(self, path: str, draft: str) -> bool:
        return any(held[:2] == (path, draft) for held in self._held.values())

    def __len__(self) -> int:
        with self._lock:
            return len(self._held)

    def __iter__(self) -> Iterator[str]:
        with self._lock:
            return iter(list(self._held))
