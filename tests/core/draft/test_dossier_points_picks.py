import pytest

from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._outline import span_digest
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from tests.skeleton_kit import OVERVIEW, SYNC, skeleton

pytestmark = pytest.mark.usefixtures("isolated_config")

LOOP = "A digital twin closes the loop."
SHADOW = "A shadow only listens."
WHY = "Why Twins Need Standards"


def named(line, *picks, heading=WHY, outline=True):
    draft = skeleton(f"# T\n\n## {WHY}\n\n**Unused pick:** {line}\n")
    if outline:
        held = "".join(f"- `{key}`, p. {page}: {span}\n" for key, page, span in picks)
        text = f"# T\n\n## {heading}\n\npicks:\n{held}"
        (dossier_dir(draft) / "outline.md").write_text(text, encoding="utf-8")
    (found,) = build_dossier_points(str(draft))["unused_picks"]
    assert found.pop("line") == 5
    return tuple(found.values())


@pytest.mark.parametrize(
    "line",
    [
        f"`{OVERVIEW}`, p. 1: {LOOP}",
        f"{OVERVIEW} (p. 1), “A digital twin closes…”",
        f"`{OVERVIEW}`",
        f"`{OVERVIEW}`, p. ?: a digital twin",
    ],
)
def test_a_line_names_its_pick_however_much_of_it_it_quotes(line):
    held = (OVERVIEW, 1, LOOP, WHY, span_digest(LOOP))
    assert named(line, (OVERVIEW, 1, LOOP), (SYNC, 2, SHADOW)) == held


def test_of_two_picks_of_one_paper_the_words_choose():
    found = named(f"`{OVERVIEW}`, p. 1: A shadow", (OVERVIEW, 1, LOOP), (OVERVIEW, 1, SHADOW))
    assert found[2:] == (SHADOW, WHY, span_digest(SHADOW))


def test_with_the_same_words_the_page_chooses():
    found = named(f"`{OVERVIEW}`, p. 3", (OVERVIEW, 1, LOOP), (OVERVIEW, 3, SHADOW))
    assert found[1:3] == (3, SHADOW)


def test_two_picks_that_fit_alike_are_not_told_apart():
    found = named(f"`{OVERVIEW}`", (OVERVIEW, 1, LOOP), (OVERVIEW, 1, SHADOW))
    assert found == (OVERVIEW, None, "", None, None)


def test_a_pick_under_another_heading_is_named_with_that_heading():
    found = named(f"`{OVERVIEW}`, p. 1: {LOOP}", (OVERVIEW, 1, LOOP), heading="Elsewhere")
    assert found[3] == "Elsewhere"


def test_words_no_pick_of_the_paper_has_name_none():
    found = named(f"`{OVERVIEW}`, p. 1: Something else", (OVERVIEW, 1, LOOP))
    assert found == (OVERVIEW, 1, "Something else", None, None)


def test_a_paper_the_outline_does_not_pick_names_none():
    line = f"`{SYNC}`, p. 1: {LOOP}"
    assert named(line, (OVERVIEW, 1, LOOP)) == (None, None, line, None, None)
    assert named(line, outline=False) == (None, None, line, None, None)
