import shlex

import pytest

from chitragupta.cli import figure as cli
from chitragupta.core.figure import _commands
from tests.cli._authored import Written, assert_refusal_twin
from tests.cli._same_dict import assert_same_dict


@pytest.mark.parametrize("layout", ["pipeline", "zoned-spine"])
def test_new_prints_what_it_created_and_writes_the_same_figure(
    figures, tmp_path, request, layout, capsys
):
    request.getfixturevalue("with_twin" if layout == "pipeline" else "without_twin")
    written = Written(tmp_path)
    document = assert_same_dict(
        "figure new", [str(figures), "flow", "--layout", layout], capsys, between=written.between
    )
    changed = written.changed()
    assert list(document) == [
        "verb",
        "command",
        "version",
        "layout",
        "figure",
        "twin",
        "twin_written",
        "sync",
        "notes",
    ]
    assert document["command"] == shlex.join(
        ["python", "-m", "chitragupta.figure", "new", str(figures), "flow", "--layout", layout]
        + ["--json"]
    )
    assert document["twin_written"] is (layout == "pipeline")
    assert [name.rsplit("/", 1)[-1] for name in changed] == (
        ["flow.tex", "flow.txt"] if layout == "pipeline" else ["flow.tex"]
    )


def _broken():
    raise OSError("cg-figstyle.tex: gone")


@pytest.mark.parametrize("broken", [False, True], ids=["exists", "broken-install"])
def test_a_refusal_exits_two_with_one_document(figures, tmp_path, monkeypatch, broken, capsys):
    if broken:
        monkeypatch.setattr(_commands, "load_house", _broken)
    else:
        (figures / "flow.tex").write_text("mine", encoding="utf-8")
    argv = ["new", str(figures), "flow", "--layout", "pipeline"]
    document, _ = assert_refusal_twin(
        cli.main, argv, capsys, Written(tmp_path), "figure new", "refused", 2
    )
    assert broken or (figures / "flow.tex").read_text(encoding="utf-8") == "mine"
    assert document["notes"] == []
