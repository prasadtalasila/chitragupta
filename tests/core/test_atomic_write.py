import os

import pytest

from chitragupta.core import _atomic_write
from chitragupta.core._atomic_write import write_atomically


def test_bytes_are_written_as_given(tmp_path):
    target = tmp_path / "k.txt"
    write_atomically(target, b"caf\xe9\f")
    assert target.read_bytes() == b"caf\xe9\f"


def test_text_is_utf_8_whatever_the_locale(tmp_path):
    target = tmp_path / "k.txt"
    write_atomically(target, "Łódź\f")
    assert target.read_bytes() == "Łódź\f".encode("utf-8")


def test_an_existing_file_is_replaced_whole(tmp_path):
    target = tmp_path / "k.txt"
    target.write_bytes(b"old")
    write_atomically(target, b"new")
    assert target.read_bytes() == b"new"
    assert [p.name for p in tmp_path.iterdir()] == ["k.txt"]


def test_a_failed_write_keeps_the_old_file_and_removes_its_temp(tmp_path, monkeypatch):
    target = tmp_path / "k.txt"
    target.write_bytes(b"old")

    def full_disk(src, dst):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(_atomic_write.os, "replace", full_disk)
    with pytest.raises(OSError, match="No space left"):
        write_atomically(target, b"new")
    assert target.read_bytes() == b"old"
    assert [p.name for p in tmp_path.iterdir()] == ["k.txt"]


def test_the_temp_name_never_carries_the_target_suffix(tmp_path, monkeypatch):
    seen = []
    real_replace = os.replace

    def spy(src, dst):
        seen.append(os.path.basename(src))
        real_replace(src, dst)

    monkeypatch.setattr(_atomic_write.os, "replace", spy)
    write_atomically(tmp_path / "k.passages.json", "[]")
    assert not seen[0].endswith(".passages.json")
    assert seen[0].startswith("k.passages.json.tmp-")


def test_an_interrupted_write_removes_its_temp(tmp_path, monkeypatch):
    target = tmp_path / "k.txt"
    target.write_bytes(b"old")

    def interrupted(src, dst):
        raise KeyboardInterrupt

    monkeypatch.setattr(_atomic_write.os, "replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        write_atomically(target, b"new")
    assert target.read_bytes() == b"old"
    assert [p.name for p in tmp_path.iterdir()] == ["k.txt"]
