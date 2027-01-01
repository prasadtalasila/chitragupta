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


# The page tells it from any other conflict by `REASON`, never by the message.
class Dropped(Conflict):
    REASON = "busy"
    http_status = 503


class InFlight:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: dict[str, tuple[str, str, object]] = {}

    def claim(
        self, key: str, draft: str, path: str, excludes: tuple[str, ...]
    ) -> Callable[[], None]:
        """Refused while `key` is held, or a route in `excludes` runs on the draft."""
        claimed = object()
        with self._lock:
            if key in self._held or any(self._holds(each, draft) for each in excludes):
                raise Dropped(BUSY)
            self._held[key] = (path, draft, claimed)

        def release() -> None:
            with self._lock:
                if key in self._held and self._held[key][2] is claimed:
                    del self._held[key]

        return release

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
