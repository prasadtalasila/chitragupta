import pytest

from chitragupta.cli import figure as cli
from chitragupta.core import config
from chitragupta.core.figure import _commands
from chitragupta.core.figure._look import look
from tests.cli._same_dict import assert_same_dict
from tests.kits.figure import FIGURE_PICTURE as PICTURE

TEXT = "# A\n\n<!-- figure: figures/flow -->\n\n<!-- figure: figures/gone -->\n"


@pytest.fixture
def draft(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    path = config.DRAFTS_DIR / "dt" / "survey.md"
    (path.parent / "figures").mkdir(parents=True)
    path.write_text(TEXT, encoding="utf-8")
    for name in ("flow", "alone"):
        (path.parent / "figures" / f"{name}.tex").write_text(PICTURE, encoding="utf-8")
    return path


def test_it_lists_each_figure_and_what_is_missing(draft, fake_tex, capsys):
    look(draft.parent / "figures" / "flow.tex")
    assert cli.main(["list", str(draft)]) == 0
    assert capsys.readouterr().out == (
        "Figures of content/drafts/dt/survey.md:\n"
        "  content/drafts/dt/figures/flow.tex  (line 3)\n"
        "      The house style is not in this figure yet.\n"
        "      Picture: content/rendered/dt/figures/flow.look.png\n"
        "  content/drafts/dt/figures/alone.tex  (not in the draft)\n"
        "      The house style is not in this figure yet.\n"
        "  figures/gone  (line 5): it has no .tex file\n"
        "Figure conventions: A survey, a thesis chapter or a textbook chapter can use them.\n"
    )


def test_a_draft_with_none_says_so(draft, capsys):
    draft.write_text("# A\n", encoding="utf-8")
    (draft.parent / "figures" / "flow.tex").unlink()
    (draft.parent / "figures" / "alone.tex").unlink()
    assert cli.main(["list", str(draft)]) == 0
    assert capsys.readouterr().out.startswith("No figures in content/drafts/dt/survey.md.\n")


def test_the_text_and_the_document_hold_the_same(draft, capsys):
    document = assert_same_dict("figure list", [str(draft)], capsys)
    assert [each["name"] for each in document["figures"]] == ["figures/flow", "figures/alone"]


def test_a_broken_install_exits_two(draft, monkeypatch, capsys):
    def broken():
        raise OSError("cg-figstyle.tex: not found")

    monkeypatch.setattr(_commands, "load_house", broken)
    assert cli.main(["list", str(draft)]) == 2
    assert capsys.readouterr().err.startswith("figure list: cannot read the house block")


def test_a_draft_that_is_not_there_exits_one(draft, capsys):
    assert cli.main(["list", str(draft.with_name("none.md"))]) == 1
    assert capsys.readouterr().err.startswith("figure list: No such draft: ")
