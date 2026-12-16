import errno
import os
import subprocess
import sys
import types

import pytest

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
    return subprocess.run([sys.executable, "-c", code, str(lock)], check=False).returncode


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
def windows(monkeypatch):
    def install(**kwargs):
        fake = FakeMsvcrt(**kwargs)
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setitem(sys.modules, "msvcrt", fake)
        return fake

    return install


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
