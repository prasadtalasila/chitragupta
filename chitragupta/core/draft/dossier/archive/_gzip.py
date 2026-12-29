"""A gzip file read by our own loop, not `GzipFile`'s: that one passes over any number of empty
members inside one read, where nothing can count them or stop.
"""

import io
import tarfile
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

_MAGIC = b"\x1f\x8b"
_CHUNK = 1 << 17
# Has zlib read each member's header and check its sum and length.
_GZIP = 16 + zlib.MAX_WBITS


class _Unpacked(io.RawIOBase):
    """`tick` runs before every step, each of which is short whatever the file holds, so it may
    raise to stop a read that takes too long.
    """

    def __init__(
        self,
        file: BinaryIO,
        members: int,
        too_many: Callable[[], Exception],
        tick: Callable[[], None],
    ) -> None:
        super().__init__()
        self._file = file
        self._most = members
        self._too_many = too_many
        self._tick = tick
        self._start()

    def _start(self) -> None:
        self._file.seek(0)
        self._packed = b""
        self._members = 0
        self._member = None
        self._at = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def close(self) -> None:
        self._file.close()
        super().close()

    def _next_member(self) -> bool:
        while not self._packed:
            self._tick()
            self._packed = self._file.read(_CHUNK)
            if not self._packed:
                return False
            if self._members:
                self._packed = self._packed.lstrip(b"\0")
        if len(self._packed) < len(_MAGIC):
            self._packed += self._file.read(_CHUNK)
        if not self._packed.startswith(_MAGIC):
            after = "something that is not gzip follows its end."
            raise tarfile.ReadError(after if self._members else "not a gzip file")
        self._members += 1
        if self._members > self._most:
            raise self._too_many()
        self._member = zlib.decompressobj(_GZIP)
        return True

    def _inflated(self, most: int) -> bytes:
        try:
            data = self._member.decompress(self._packed, most)
        except zlib.error as error:
            if "incorrect data check" in str(error):
                raise tarfile.ReadError("CRC check failed: the file is damaged.") from error
            raise
        if self._member.eof:
            self._packed = self._member.unused_data.lstrip(b"\0")
            self._member = None
        else:
            self._packed = self._member.unconsumed_tail
        return data

    def _next(self, most: int) -> bytes:
        """Nothing only at the end of the file."""
        data = b""
        while not data:
            self._tick()
            if self._member is None:
                if not self._next_member():
                    break
            elif not self._packed:
                self._packed = self._file.read(_CHUNK)
                if not self._packed:
                    raise EOFError(
                        "Compressed file ended before the end-of-stream marker was reached"
                    )
            data = self._inflated(most)
        self._at += len(data)
        return data

    def readinto(self, buffer) -> int:
        data = self._next(len(buffer))
        buffer[: len(data)] = data
        return len(data)

    def seek(self, to: int, _whence: int = io.SEEK_SET) -> int:
        """Always from the start: `BufferedReader` works out the rest."""
        if to < self._at:
            self._start()
        while self._at < to and self._next(min(to - self._at, _CHUNK)):
            pass
        return self._at

    def tell(self) -> int:
        return self._at


def unpacked(
    path: Path, members: int, too_many: Callable[[], Exception], tick: Callable[[], None]
) -> io.BufferedReader:
    return io.BufferedReader(_Unpacked(path.open("rb"), members, too_many, tick), _CHUNK)
