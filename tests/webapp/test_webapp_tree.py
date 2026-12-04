import os

from tests.webapp._tree import tree_state

PAST = 1_600_000_000


def _project(tmp_path):
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "ledger.sqlite").write_bytes(b"ledger")
    (tmp_path / "content" / "cache").mkdir()
    (tmp_path / "content" / "cache" / "index.json").write_text("{}", encoding="utf-8")
    for path in [*tmp_path.rglob("*"), tmp_path]:
        os.utime(path, (PAST, PAST))
    return tmp_path


def test_it_names_every_entry_with_its_kind_and_a_files_digest(tmp_path):
    found = tree_state(_project(tmp_path))
    assert sorted(found) == [
        ".",
        "content",
        "content/cache",
        "content/cache/index.json",
        "content/ledger.sqlite",
    ]
    assert found["content"][0] == "dir"
    assert found["content"][4] is None
    assert found["content/ledger.sqlite"][0] == "file"
    assert len(found["content/ledger.sqlite"][4]) == 64


def test_a_file_created_and_removed_still_shows(tmp_path):
    root = _project(tmp_path)
    before = tree_state(root)
    scratch = root / "content" / "ledger.sqlite-journal"
    scratch.write_bytes(b"")
    scratch.unlink()
    assert tree_state(root) != before


def test_a_rewrite_with_the_same_bytes_still_shows(tmp_path):
    root = _project(tmp_path)
    before = tree_state(root)
    (root / "content" / "ledger.sqlite").write_bytes(b"ledger")
    assert tree_state(root) != before


def test_an_excluded_directory_is_left_out_whole(tmp_path):
    root = _project(tmp_path)
    before = tree_state(root, exclude=["content/cache"])
    assert "content/cache" not in before
    (root / "content" / "cache" / "index.json").write_text("{ }", encoding="utf-8")
    assert tree_state(root, exclude=["content/cache"]) == before


def test_a_cache_created_in_a_directory_leaves_only_that_directorys_size_and_mtime_unseen(
    tmp_path,
):
    root = _project(tmp_path)
    cached = ["content/index.json"]
    before = tree_state(root, exclude=cached, parent_of=cached)
    (root / "content" / "index.json").write_text("{}", encoding="utf-8")
    after = tree_state(root, exclude=cached, parent_of=cached)
    assert after == before
    assert after["content"][1:3] == (None, None)
    assert after["."][2] == PAST * 10**9


def test_another_change_in_that_directory_still_shows(tmp_path):
    root = _project(tmp_path)
    cached = ["content/index.json"]
    before = tree_state(root, exclude=cached, parent_of=cached)
    (root / "content" / "notes.md").write_text("x", encoding="utf-8")
    assert tree_state(root, exclude=cached, parent_of=cached) != before
