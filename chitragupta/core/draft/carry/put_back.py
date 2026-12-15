"""Putting files back when a carry, or its Undo, fails part way: each
file it changed is written back from the bytes held before its first
write, each file it created is deleted, and each directory it made is
removed once empty. Every path is tried; those that could not be put
back are named in one error, with the snapshots to recover them from."""

from contextlib import suppress
from itertools import takewhile
from pathlib import Path

from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.dossier import draft_relpath


class PutBackFailed(OSError):
    """A failed write whose put-back left some files as they now are."""


class Held:
    def __init__(self) -> None:
        self.files: dict[Path, bytes | None] = {}
        self.made: list[Path] = []

    def hold(self, path: Path) -> None:
        """Keep `path`'s bytes, or that it is absent, before its first write."""
        self.files.setdefault(path, path.read_bytes() if path.is_file() else None)

    def make_parent(self, path: Path) -> None:
        self.made += takewhile(lambda folder: not folder.exists(), path.parents)
        path.parent.mkdir(parents=True, exist_ok=True)

    def put_back(self, what: str, snapshots: list[str], error: BaseException) -> None:
        failed = []
        for path, raw in reversed(self.files.items()):
            try:
                if raw is None:
                    path.unlink(missing_ok=True)
                else:
                    write_atomically(path, raw)
            except Exception:  # noqa: BLE001 - every other path is still put back
                failed.append(draft_relpath(path))
        for folder in sorted(self.made, key=lambda found: len(found.parts), reverse=True):
            with suppress(OSError):
                folder.rmdir()
        if failed:
            raise PutBackFailed(
                f"{what} failed, and {', '.join(failed)} could not be put back. "
                f"Recover them from the snapshots {', '.join(snapshots)}."
            ) from error
