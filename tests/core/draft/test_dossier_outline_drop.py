import hashlib

import pytest

from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._outline import build_dossier_outline
from chitragupta.core.draft.dossier._outline_drop import build_dossier_drop_pick
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.skeleton_kit import OVERVIEW, SYNC, dossier_with

pytestmark = pytest.mark.usefixtures("isolated_config")

ONE = f"- `{SYNC}`, p. 3: first span"
TWO = f"- `{SYNC}`, p. 3: second span"
OUTLINE = (
    f"## A\n\n<!-- was\npicks:\n{ONE}\n-->\nbrief: b\n{ONE}\n\nqueries:\n- q\npicks:\n{ONE}\n{TWO}\n"
    f"\nclaim: c\n\n## B\n\npicks:\n\n{ONE}\n<!-- note -->\n\n## C\n\nclaim: z"
)


def digest(span):
    return hashlib.sha256(span.encode("utf-8")).hexdigest()[:12]


def drafted(outline=OUTLINE, text="## A\n\nw\n"):
    draft = dossier_with("topic/survey.md", "survey")
    if text is not None:
        draft.write_text(text, encoding="utf-8")
    if outline is not None:
        outline_of(draft).write_bytes(outline.encode("utf-8"))
    return draft


def outline_of(draft):
    return dossier_dir(draft) / "outline.md"


def drop(draft, heading="A", citekey=SYNC, span="first span", **kwargs):
    return build_dossier_drop_pick(str(draft), heading, citekey, digest(span), **kwargs)


def test_the_outlines_picks_carry_the_digest_that_names_them():
    sections = build_dossier_outline(str(drafted()))["sections"]
    assert [pick["digest"] for pick in sections[0]["picks"]] == [
        digest("first span"),
        digest("second span"),
    ]


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
@pytest.mark.parametrize("span, line", [("first span", ONE), ("second span", TWO)])
def test_the_right_line_goes_when_two_picks_share_a_paper(ending, span, line):
    draft = drafted(OUTLINE.replace("\n", ending))
    found = drop(draft, span=span, apply=True)
    assert (found["entry"], found["label"], found["applied"]) == (line, False, True)
    head, tail = OUTLINE.split("- q\npicks:\n")
    expected = f"{head}- q\npicks:\n{tail.replace(line + chr(10), '', 1)}"
    assert outline_of(draft).read_bytes() == expected.replace("\n", ending).encode("utf-8")


def test_an_emptied_label_goes_too():
    draft = drafted()
    assert drop(draft, "B", apply=True)["label"] is True
    expected = OUTLINE.replace(f"## B\n\npicks:\n\n{ONE}\n", "## B\n\n\n")
    assert outline_of(draft).read_text("utf-8") == expected


def test_a_line_that_is_no_pick_keeps_the_label():
    draft = drafted(f"## A\n\npicks:\n{ONE}\nmine\n")
    assert drop(draft, apply=True)["label"] is False
    assert outline_of(draft).read_text("utf-8") == "## A\n\npicks:\nmine\n"


def test_a_dry_run_writes_nothing():
    draft = drafted()
    found = drop(draft)
    assert (found["applied"], found["entry"], found["heading"]) == (False, ONE, "A")
    assert outline_of(draft).read_text("utf-8") == OUTLINE


@pytest.mark.parametrize(
    "outline, where, refusal, says",
    [
        (OUTLINE, {"heading": "Z"}, NotFound, "no section `Z`"),
        (OUTLINE, {"heading": "C"}, NotFound, "no pick"),
        (OUTLINE, {"citekey": OVERVIEW}, NotFound, "no pick"),
        (OUTLINE, {"span": "other"}, NotFound, "no pick"),
        (OUTLINE.replace("## C", "## A"), {}, Conflict, "in the outline twice"),
        (f"## A\n\npicks:\n{ONE}\n{ONE}\n", {}, Conflict, "that pick twice"),
        (None, {}, NotFound, "No outline.md"),
    ],
)
def test_each_refusal_writes_nothing(outline, where, refusal, says):
    draft = drafted(outline)
    with pytest.raises(refusal, match=says):
        drop(draft, **where, apply=True)
    if outline is not None:
        assert outline_of(draft).read_text("utf-8") == outline


@pytest.mark.parametrize("given", ["", "abc", "A" * 12, "0" * 13])
def test_a_digest_of_another_shape_is_refused(given):
    with pytest.raises(UsageRefused, match="12 lowercase hex"):
        build_dossier_drop_pick(str(drafted()), "A", SYNC, given)


@pytest.mark.parametrize(
    "outline, text, expected",
    [
        (f"## A\n\npicks:\n{ONE}\n", "## A\n\nw\n", True),
        (f"## A\n\npicks:\n{ONE}\n", None, True),
        (f"## A\n\npicks:\n{ONE}\n", f"## A\n\n**Unused pick:** x\n[@{SYNC}]\n", True),
        (f"## A\n\npicks:\n{ONE}\n", f"## A\n\n**Point:** x\ny [@{SYNC}]\n", False),
        (f"## A\n\npicks:\n{ONE}\n{TWO}\n", "## A\n\nw\n", False),
        (f"## A\n\npicks:\n{ONE.replace(SYNC, 'other_2024')}\n", "## A\n\nw\n", False),
    ],
)
def test_the_evidence_block_can_be_pruned_once_nothing_uses_the_paper(outline, text, expected):
    draft = drafted(outline, text)
    citekey = SYNC if SYNC in outline else "other_2024"
    assert drop(draft, citekey=citekey)["prunable"] is expected
