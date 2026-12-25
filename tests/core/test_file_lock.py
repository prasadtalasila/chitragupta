import errno
import os
import sys
import types

import pytest

from tests.conftest import run_python
from chitragupta.core import _file_lock
from chitragupta.core._file_lock import Busy, held, is_held

CHILD_IS_HELD = (
    "import sys; from pathlib import Path; from chitragupta.core._file_lock import is_held;"
    "sys.exit(int(is_held(Path(sys.argv[1]))))"
)
CHILD_HOLDS = (
    "import os, sys; from pathlib import Path; from chitragupta.core._file_lock import held;"
    "cm = held(Path(sys.argv[1])); cm.__enter__(); os._exit(0)"
)


def _child(code, lock):
    return run_python("-c", code, str(lock)).returncode


def test_a_second_holder_is_told_busy(tmp_path):
    lock = tmp_path / "x.lock"
    with held(lock):
        assert _child(CHILD_IS_HELD, lock) == 1
    assert not is_held(lock)
    assert _child(CHILD_IS_HELD, lock) == 0


def test_a_dead_holders_lock_is_free(tmp_path):
    lock = tmp_path / "x.lock"
    assert _child(CHILD_HOLDS, lock) == 0
    assert lock.exists() and not is_held(lock)
    with held(lock):
        pass


def test_a_second_open_in_this_process_is_busy(tmp_path):
    lock = tmp_path / "x.lock"
    with held(lock):
        assert is_held(lock)
        with pytest.raises(Busy), held(lock):
            pass
    assert lock.exists()


def test_a_missing_file_is_not_held_and_is_not_created(tmp_path):
    lock = tmp_path / "gone.lock"
    assert not is_held(lock)
    assert not lock.exists()


def test_held_creates_the_parent_folder(tmp_path):
    with held(tmp_path / "a" / "b.lock"):
        pass
    assert (tmp_path / "a" / "b.lock").exists()


def test_the_lock_is_released_when_the_body_raises(tmp_path):
    lock = tmp_path / "x.lock"
    with pytest.raises(RuntimeError), held(lock):
        raise RuntimeError
    assert not is_held(lock)


@pytest.fixture
def busy_once(monkeypatch):
    taken = []
    pauses = []
    real = _file_lock._take

    def take(fd):
        taken.append(fd)
        if len(taken) == 1:
            raise Busy
        real(fd)

    monkeypatch.setattr(_file_lock, "_take", take)
    monkeypatch.setattr(_file_lock, "_pause", lambda: pauses.append(_file_lock.RETRY_AFTER))
    return taken, pauses


def test_held_takes_a_lock_that_a_probe_held_for_an_instant(tmp_path, busy_once):
    taken, pauses = busy_once
    with held(tmp_path / "x.lock"):
        assert (len(taken), pauses) == (2, [_file_lock.RETRY_AFTER])


def test_is_held_reads_a_lock_a_probe_held_for_an_instant_as_free(tmp_path, busy_once):
    lock = tmp_path / "x.lock"
    lock.write_bytes(b"")
    taken, pauses = busy_once
    assert not is_held(lock)
    assert (len(taken), len(pauses)) == (2, 1)


def test_a_lock_still_busy_after_the_pause_is_busy(tmp_path, monkeypatch):
    pauses = []
    monkeypatch.setattr(_file_lock, "_pause", lambda: pauses.append(1))
    lock = tmp_path / "x.lock"
    with held(lock):
        assert is_held(lock)
        with pytest.raises(Busy), held(lock):
            pass
    assert pauses == [1, 1]


def test_the_pause_waits_a_short_while(monkeypatch):
    waited = []
    monkeypatch.setattr(_file_lock.time, "sleep", waited.append)
    _file_lock._pause()
    assert waited == [_file_lock.RETRY_AFTER]
    assert 0 < _file_lock.RETRY_AFTER <= 0.1


@pytest.mark.skipif(sys.platform == "win32", reason="flock is POSIX-only")
def test_an_unexpected_os_error_is_not_mistaken_for_busy(tmp_path, monkeypatch):
    def broken(fd, op):
        raise OSError(errno.EIO, "io")

    monkeypatch.setattr("fcntl.flock", broken)
    with pytest.raises(OSError) as raised, held(tmp_path / "x.lock"):
        pass
    assert not isinstance(raised.value, Busy)


class FakeMsvcrt(types.ModuleType):
    LK_NBLCK = 2

    def __init__(self, error=None):
        super().__init__("msvcrt")
        self.calls = []
        self.error = error

    def locking(self, fd, mode, nbytes):
        self.calls.append((mode, os.lseek(fd, 0, os.SEEK_CUR), nbytes))
        if self.error is not None:
            raise self.error


@pytest.fixture
def windows(install_msvcrt):
    return lambda **kwargs: install_msvcrt(FakeMsvcrt(**kwargs))


def test_windows_locks_one_byte_at_offset_zero(tmp_path, windows):
    fake = windows()
    lock = tmp_path / "x.lock"
    with held(lock):
        pass
    assert fake.calls == [(FakeMsvcrt.LK_NBLCK, 0, 1)]
    assert not is_held(lock)


def test_windows_refusal_is_busy(tmp_path, windows):
    windows(error=PermissionError("locked"))
    lock = tmp_path / "x.lock"
    with pytest.raises(Busy), held(lock):
        pass
    assert is_held(lock)
