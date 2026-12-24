import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier import _init_create
from chitragupta.core.draft.dossier._init_style import build_dossier_init
from chitragupta.core.draft.dossier._stage import SKELETON_GENRES, stage_of
from chitragupta.core.draft.dossier._status import build_dossier_status
from chitragupta.core.draft.dossier._steps import steps_entry
from chitragupta.core.refusals import Conflict
from tests.skeleton_kit import SURVEY, set_line, skeleton

pytestmark = pytest.mark.usefixtures("isolated_config")

LATER = ["drafted", "references", "rendered", "stamped"]


@pytest.fixture
def path():
    found = config.DRAFTS_DIR / "topic" / "new.md"
    found.parent.mkdir(parents=True)
    return found


def stage(draft):
    return stage_of(dossier.dossier_dir(draft))


@pytest.mark.parametrize("genre", SKELETON_GENRES)
def test_a_new_dossier_is_planned(path, genre):
    assert build_dossier_init(str(path), genre, skeleton=True)["stage"] == "skeleton-planned"
    assert stage(path) == "skeleton-planned"


def test_without_the_flag_there_is_no_stage(path):
    assert build_dossier_init(str(path), "survey")["stage"] is None
    assert "stage" not in (dossier.dossier_dir(path) / "scope.md").read_text("utf-8")


def test_with_a_title_the_draft_the_scope_and_the_stage_are_written_together(path):
    scope = {"reader": "An engineer.", "covers": "Twins."}
    found = build_dossier_init(str(path), "survey", title="Twins", scope=scope, skeleton=True)
    assert (found["stage"], path.read_text("utf-8")) == ("skeleton-planned", "# Twins\n")
    assert "--skeleton" in found["command"]


def test_with_a_title_a_failure_leaves_nothing(path, monkeypatch):
    def fails(*args):
        raise OSError("full")

    monkeypatch.setattr(_init_create, "set_stage", fails)
    with pytest.raises(OSError):
        build_dossier_init(str(path), "survey", title="Twins", skeleton=True)
    assert not path.exists() and not dossier.dossier_dir(path).exists()


@pytest.mark.parametrize(
    "text",
    [None, "", "# T\n", "---\nlang: en-GB\n---\n\n# T\n\n## A\n\n<!-- a note -->\n\n### B\n"],
)
def test_an_existing_dossier_is_planned_while_its_draft_holds_no_text(path, text):
    dossier.init(path, "survey")
    if text is not None:
        path.write_text(text, encoding="utf-8")
    assert build_dossier_init(str(path), "survey", skeleton=True)["created"] == []
    assert build_dossier_init(str(path), "survey", skeleton=True)["stage"] == "skeleton-planned"


def test_a_tex_draft_of_headings_is_planned_too():
    draft = skeleton("\\section{T}\n\\label{sec:t}\n% note\n", "topic/t.tex", "thesis-chapter")
    assert build_dossier_init(str(draft), "thesis-chapter", skeleton=True)["stage"]


@pytest.mark.parametrize("text", [SURVEY, "# T\n\nProse.\n", "# T\n\n```\ncode\n```\n"])
def test_a_draft_that_holds_text_is_refused_and_nothing_is_written(path, text):
    path.write_text(text, encoding="utf-8")
    with pytest.raises(Conflict, match="more than a title"):
        build_dossier_init(str(path), "survey", skeleton=True)
    assert not dossier.dossier_dir(path).exists()


@pytest.mark.parametrize("genre", sorted(set(dossier.GENRES) - set(SKELETON_GENRES)))
def test_another_genre_is_refused_naming_the_three(path, genre):
    with pytest.raises(DossierError) as refused:
        build_dossier_init(str(path), genre, title="T", skeleton=True)
    assert all(name in str(refused.value) for name in SKELETON_GENRES)
    assert not dossier.dossier_dir(path).exists()


def test_the_recorded_genre_wins_over_the_argument(path):
    dossier.init(path, "tutorial")
    with pytest.raises(DossierError, match="tutorial"):
        build_dossier_init(str(path), "survey", skeleton=True)


@pytest.mark.parametrize("at", ["skeleton", "expanding", "draft", "revised"])
def test_a_draft_past_planning_is_refused(path, at):
    dossier.init(path, "survey")
    set_line(path, at)
    with pytest.raises(Conflict, match=f"already at {at}"):
        build_dossier_init(str(path), "survey", skeleton=True)


def tasks(entry):
    return {task["id"]: task for one in entry["stages"] for task in one["tasks"]}


@pytest.mark.parametrize("at", ["skeleton-planned", "skeleton", "expanding"])
def test_the_steps_only_prose_can_finish_are_pending_until_it_is_written(at):
    draft = skeleton(f"{SURVEY}\n## References\n\n[1] x\n")
    done = {name for name, task in tasks(steps_entry(draft)).items() if task["state"] == "done"}
    assert {"references"} <= done
    set_line(draft, at)
    entry = steps_entry(draft)
    pending = [t for t in tasks(entry).values() if t["evidence"].endswith(f"it is at {at}.")]
    assert (entry["stage"], len(pending)) == (at, len(LATER))
    assert {task["state"] for task in pending} == {"pending"}


@pytest.mark.parametrize("at", [None, "draft"])
def test_the_steps_of_a_finished_draft_read_the_draft(at):
    draft = skeleton()
    if at:
        set_line(draft, at)
    entry = steps_entry(draft)
    assert entry["stage"] == at
    assert not [t for t in tasks(entry).values() if "not written yet" in t["evidence"]]


@pytest.mark.parametrize("as_json", [False, True])
def test_status_carries_the_stage(as_json):
    draft = skeleton()
    set_line(draft, "expanding")
    (entry,) = build_dossier_status(str(draft), as_json=as_json)["dossiers"]
    assert entry["stage"] == "expanding"
