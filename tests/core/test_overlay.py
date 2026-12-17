from chitragupta.core import overlay


def test_a_read_sees_the_planned_text_and_only_inside_the_block(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("on disk", encoding="utf-8")
    with overlay.over({path: "planned"}):
        assert overlay.read(path) == "planned"
    assert overlay.read(path) == "on disk"


def test_a_planned_file_exists_before_it_is_written(tmp_path):
    path = tmp_path / "new.md"
    assert overlay.is_file(path) is False
    with overlay.over({path: "planned"}):
        assert overlay.is_file(path) is True
    assert overlay.is_file(path) is False


def test_a_path_is_matched_whatever_way_it_is_spelled(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("on disk", encoding="utf-8")
    with overlay.over({tmp_path / "sub" / ".." / "a.md": "planned"}):
        assert overlay.read(path) == "planned"


def test_the_overlay_ends_when_the_block_raises(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("on disk", encoding="utf-8")
    try:
        with overlay.over({path: "planned"}):
            raise ValueError
    except ValueError:
        pass
    assert overlay.read(path) == "on disk"
