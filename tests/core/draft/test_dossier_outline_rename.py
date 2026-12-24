import pytest

from chitragupta.core import _journal
from chitragupta.core._journal_steps import Unplaced
from chitragupta.core.draft.dossier import _outline_rename, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._outline_rename import build_dossier_rename_heading
from chitragupta.core.refusals import Conflict, NotFound
from tests.skeleton_kit import OVERVIEW, SYNC, dossier_with

pytestmark = pytest.mark.usefixtures("isolated_config")

OUTLINE = (
    "# Mine\n\n<!-- an example\n## Old  name\n-->\n\n## First\n\nbrief: Old name\n\n"
    f"###   Old name  \n\nclaim: keep Old name\nqueries:\n- Old name\npicks:\n- `{SYNC}`, p. 3: Old name\n"
    "\n## Last\n\nclaim: z"
)
EVIDENCE = (
    f"<!-- - figures (Old name): Figure 9 of [@{SYNC}] -->\n## `{SYNC}`\n\n"
    f"claim: Old name\n- figures (Old name): Figure 1 of [@{SYNC}], p.7\n"
    f"figures (Old  name): none referenced\n- figures (Old name two): Figure 2 of [@{SYNC}]\n"
    f"\n## `{OVERVIEW}`\n\n- figures (First): Figure 3 of [@{OVERVIEW}], p.7\n"
)


def drafted(outline=OUTLINE, evidence=EVIDENCE, text="# T\n\n## First\n\n## New: name\n"):
    draft = dossier_with("topic/survey.md", "survey")
    draft.write_text(text, encoding="utf-8")
    if outline is not None:
        file_of(draft, "outline.md").write_bytes(outline.encode("utf-8"))
    file_of(draft, "evidence.md").write_bytes(evidence.encode("utf-8"))
    return draft


def file_of(draft, name):
    return dossier_dir(draft) / name


def held(draft):
    files = [draft, *(p for p in dossier_dir(draft).rglob("*") if p.is_file())]
    return {path: path.read_bytes() for path in files}


def rename(draft, old="Old name", new="New: name", **kwargs):
    return build_dossier_rename_heading(str(draft), old, new, **kwargs)


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_only_the_heading_and_its_figure_lines_change(ending):
    draft = drafted(OUTLINE.replace("\n", ending), EVIDENCE.replace("\n", ending))
    before = held(draft)
    found = rename(draft, apply=True)
    assert (found["applied"], found["figures"], found["unplaced"]) == (True, 2, [])
    outline = OUTLINE.replace("###   Old name  ", "###   New: name  ")
    evidence = EVIDENCE.replace("\n- figures (Old name):", "\n- figures (New: name):").replace(
        "\nfigures (Old  name)", "\nfigures (New: name)"
    )
    assert outline != OUTLINE and evidence != EVIDENCE
    assert held(draft) == before | {
        file_of(draft, "outline.md"): outline.replace("\n", ending).encode("utf-8"),
        file_of(draft, "evidence.md"): evidence.replace("\n", ending).encode("utf-8"),
    }


def test_a_dry_run_says_what_would_change_and_writes_nothing():
    draft = drafted()
    before = held(draft)
    found = rename(draft)
    assert (found["old"], found["new"], found["applied"]) == ("Old name", "New: name", False)
    assert (found["draft"], found["figures"]) == (draft_relpath(draft), 2)
    assert found["outline"] == draft_relpath(file_of(draft, "outline.md"))
    assert held(draft) == before


def test_evidence_that_names_no_such_section_is_not_written():
    draft = drafted(evidence="## x\n")
    assert rename(draft, apply=True)["figures"] == 0
    assert file_of(draft, "evidence.md").read_text("utf-8") == "## x\n"


def test_a_dossier_with_no_evidence_file_is_renamed():
    draft = drafted()
    file_of(draft, "evidence.md").unlink()
    assert rename(draft, apply=True)["figures"] == 0
    assert "### " in file_of(draft, "outline.md").read_text("utf-8")
    assert not file_of(draft, "evidence.md").exists()


@pytest.mark.parametrize(
    "outline, old, refusal, says",
    [
        (OUTLINE, "Gone", NotFound, "no section `Gone`"),
        (OUTLINE.replace("## Last", "## New: name"), "Old name", Conflict, "already has"),
        (OUTLINE.replace("## Last", "## Old name"), "Old name", Conflict, "twice"),
        (None, "Old name", NotFound, "No outline.md"),
    ],
)
def test_each_refusal_of_the_outline_writes_nothing(outline, old, refusal, says):
    draft = drafted(outline)
    before = held(draft)
    with pytest.raises(refusal, match=says):
        rename(draft, old, apply=True)
    assert held(draft) == before


def test_a_heading_the_draft_lacks_or_a_missing_draft_is_refused():
    draft = drafted()
    with pytest.raises(NotFound, match="no heading `Nowhere`"):
        rename(draft, new="Nowhere", apply=True)
    draft.unlink()
    with pytest.raises(NotFound, match="No such draft"):
        rename(draft, apply=True)


def test_when_the_second_file_cannot_be_written_the_first_is_not_either(monkeypatch):
    draft = drafted()
    before = held(draft)
    real, calls = _journal._write_file, []

    def failing(path, data):
        calls.append(path.name)
        if path.name.startswith(".evidence.md"):
            raise OSError("disk full")
        real(path, data)

    monkeypatch.setattr(_journal, "_write_file", failing)
    with pytest.raises(_journal.NotWritten):
        rename(draft, apply=True)
    assert any(name.startswith(".outline.md") for name in calls)
    assert held(draft) == before


def test_a_file_still_to_be_placed_is_named(monkeypatch):
    left = Unplaced(path="content/x", reason="held")
    outcome = _journal.Outcome(unplaced=[left])
    monkeypatch.setattr(_outline_rename, "run", lambda *_args, **_kwargs: outcome)
    assert rename(drafted(), apply=True)["unplaced"] == [left]
