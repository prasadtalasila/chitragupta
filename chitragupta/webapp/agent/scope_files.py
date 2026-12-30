"""The server's private scope directory, one scope file per session, and the one-shot entries a
person approved. Only the server writes them; no route lets the agent change one.
"""

import json
import os
import secrets
import shutil
import tempfile
from collections.abc import Iterable, Sequence
from pathlib import Path

from chitragupta.core._atomic_write import temp_sibling
from chitragupta.core.policy import scope, terminal

PREFIX = terminal.WEBAPP_DIR_PREFIX
READ = "read"
_BINARY = getattr(os, "O_BINARY", 0)


def write_private(path: Path, text: str) -> None:
    # 0600 from the first byte, `\n` endings on every platform, moved into place whole.
    tmp = temp_sibling(path)
    try:
        descriptor = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _BINARY, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(text.encode("utf-8"))
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


class ScopeFile:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.first = READ
        self._once: dict[str, tuple[str, ...]] = {}
        self._readings: tuple[tuple[str, str], ...] = ()
        self.write()

    @property
    def text(self) -> str:
        entries = (f"once {nonce} {json.dumps(list(words))}" for nonce, words in self._once.items())
        # Only a conversation that may only read is let save a reading by these.
        follows = (f"reading {json.dumps(list(each))}" for each in self._readings)
        return "\n".join([self.first, *follows, *entries]) + "\n"

    @property
    def scope(self) -> scope.Scope:
        return scope.parse(self.text, str(self.path))

    def write(self) -> None:
        write_private(self.path, self.text)

    def bind(self, draft: str | None) -> None:
        """A command already past the guard's check finishes under the old scope."""
        old, self.first = self.first, READ if draft is None else f"draft:{draft}"
        try:
            self.write()
        except OSError:
            self.first = old
            raise

    def follow(self, readings: Iterable[tuple[str, str]]) -> None:
        """Each draft and card whose reading may be saved unasked."""
        old, self._readings = self._readings, tuple(sorted(readings))
        if self._readings == old:
            return
        try:
            self.write()
        except OSError:
            self._readings = old
            raise

    def add_once(self, words: Sequence[str]) -> str:
        nonce = secrets.token_hex(8)
        self._once[nonce] = tuple(words)
        try:
            self.write()
        except OSError:
            del self._once[nonce]
            raise
        return nonce

    def remove_once(self, nonce: str) -> None:
        if self._once.pop(nonce, None) is not None:
            self.write()
        self._marker(nonce).unlink(missing_ok=True)

    def reset(self) -> None:
        for nonce in list(self._once):
            self._marker(nonce).unlink(missing_ok=True)
        self._once.clear()
        self._readings = ()
        self.first = READ
        self.write()

    def delete(self) -> None:
        for nonce in list(self._once):
            self._marker(nonce).unlink(missing_ok=True)
        self._once.clear()
        self.path.unlink(missing_ok=True)

    def _marker(self, nonce: str) -> Path:
        return self.path.with_name(f"{self.path.name}.used-{nonce}")


class ScopeDirectory:
    def __init__(self, base: Path | None = None) -> None:
        # mkdtemp makes it 0700 on POSIX; on Windows it is under the user's profile.
        self.path = Path(tempfile.mkdtemp(prefix=PREFIX, dir=base))

    def new_file(self) -> ScopeFile:
        return ScopeFile(self.path / f"scope-{secrets.token_hex(8)}")

    def remove(self) -> None:
        shutil.rmtree(self.path, ignore_errors=True)
