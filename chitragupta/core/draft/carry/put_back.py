"""Putting files back when a carry, or its Undo, fails part way: each
file it changed is written back from the bytes held before its first
write, each file it created is deleted, and each directory it made is
removed once empty. Each path is checked again, as at its write, to lie
inside the drafts' directories with no symlink on the way, since one can
appear after the write; a path that fails is left alone. Every path is
tried; those not put back are named in one error, with the snapshots to
recover them from."""

import os
from contextlib import suppress
from itertools import takewhile
from pathlib import Path

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.carry import CarryRefused
from chitragupta.core.draft.carry.assets import confined


class PutBackFailed(OSError):
    """A failed write whose put-back left some files as they now are."""


def _named(path: Path) -> str:
    # As spelled, never resolved: a symlink must not rename what is reported.
    return Path(os.path.relpath(path, config.PROJECT_ROOT)).as_posix()


def inside(path: Path, roots: list[Path]) -> Path:
    """`path`, refused unless it lies in one of `roots`, the directories a
    carry or its Undo writes in, with no symlink on the way."""
    held = [root for root in roots if path.is_relative_to(root)]
    if not held:
        raise CarryRefused(
            f"{path} lies outside the directories a carry writes in; nothing was written."
        )
    return confined(path, max(held, key=lambda found: len(found.parts)))


class Held:
    def __init__(self, roots: list[Path]) -> None:
        self.roots = roots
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
                inside(path, self.roots)
                if raw is None:
                    path.unlink(missing_ok=True)
                else:
                    write_atomically(path, raw)
            except Exception:  # noqa: BLE001 - every other path is still put back
                failed.append(_named(path))
        for folder in sorted(self.made, key=lambda found: len(found.parts), reverse=True):
            try:
                inside(folder, self.roots)
            except CarryRefused:  # pragma: no cover-windows
                failed.append(_named(folder))
                continue
            with suppress(OSError):
                folder.rmdir()
        if failed:
            raise PutBackFailed(
                f"{what} failed, and {', '.join(failed)} could not be put back. "
                f"Recover them from the snapshots {', '.join(snapshots)}."
            ) from error
