import os
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._figure_conventions import switch_on
from chitragupta.core.figure._block import load_house
from chitragupta.core.figure._list import build_figure_list
from chitragupta.core.figure._look import look
from chitragupta.core.refusals import NotFound
from tests.kits.figure import FIGURE_PICTURE as PICTURE

TEXT = "# A\n\n<!-- figure: figures/flow -->\n\n<!-- figure: figures/gone -->\n"


@pytest.fixture
def draft(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    path = config.DRAFTS_DIR / "dt" / "survey.md"
    (path.parent / "figures").mkdir(parents=True)
    path.write_text(TEXT, encoding="utf-8")
    return path


def drawn(draft, name="flow", text=None, twin=False):
    path = draft.parent / "figures" / f"{name}.tex"
    path.write_text(load_house().text + PICTURE if text is None else text, encoding="utf-8")
    if twin:
        path.with_suffix(".txt").write_text("ascii", encoding="utf-8")
    return path


def listed(draft):
    return build_figure_list(draft)["figures"]


NO_FILE = "The draft names this figure, and it has no file."


class TestTheFigures:
    def test_one_the_draft_names_with_its_line_and_twin(self, draft):
        drawn(draft, twin=True)
        assert listed(draft) == [
            {
                "path": "content/drafts/dt/figures/flow.tex",
                "name": "figures/flow",
                "line": 3,
                "marker": "<!-- figure: figures/flow -->",
                "twin": "content/drafts/dt/figures/flow.txt",
                "sync": "current",
                "said": "The house style is up to date.",
                "look": None,
                "look_digest": None,
            }
        ]

    def test_a_marker_with_no_file_is_named_with_its_line(self, draft):
        drawn(draft)
        payload = build_figure_list(draft)
        assert payload["missing"] == [{"name": "figures/gone", "line": 5, "said": NO_FILE}]
        assert payload["draft"] == "content/drafts/dt/survey.md"
        assert payload["folder"] == "content/drafts/dt/figures"
        assert "pipeline" in payload["layouts"]

    def test_a_marker_shown_in_code_names_no_figure(self, draft):
        draft.write_text(f"# A\n\n```\n{TEXT}```\n", encoding="utf-8")
        payload = build_figure_list(draft)
        assert (payload["figures"], payload["missing"]) == ([], [])

    def test_one_beside_the_draft_that_no_draft_there_names_comes_last(self, draft):
        drawn(draft)
        drawn(draft, "alone")
        drawn(draft, "theirs")
        draft.with_name("other.md").write_text("<!-- figure: figures/theirs -->\n", "utf-8")
        assert [(e["name"], e["line"]) for e in listed(draft)] == [
            ("figures/flow", 3),
            ("figures/alone", None),
        ]

    def test_one_named_twice_is_listed_once(self, draft):
        draft.write_text(TEXT + "\n<!-- figure: figures/flow -->\n", encoding="utf-8")
        drawn(draft)
        assert [e["line"] for e in listed(draft)] == [3]

    def test_a_latex_draft_names_its_figures_by_input_and_by_comment(self, draft):
        tex = draft.with_name("chapter.tex")
        tex.write_text(
            "\\section{A}\n\\input{figures/flow.tex}\n% figure: figures/flow\n"
            "\\input{elsewhere}\n\\input{figures/none.tex}\n% figure: figures/gone\n",
            encoding="utf-8",
        )
        drawn(draft)
        payload = build_figure_list(tex)
        assert [(e["name"], e["line"]) for e in payload["figures"]] == [("figures/flow", 2)]
        assert payload["missing"] == [{"name": "figures/gone", "line": 6, "said": NO_FILE}]
        assert (
            payload["figures"][0]["marker"] == "\\input{figures/flow.tex}\n% figure: figures/flow"
        )

    def test_a_draft_that_is_not_there_is_refused(self, draft):
        with pytest.raises(NotFound, match="No such draft"):
            build_figure_list(draft.with_name("none.md"))

    def test_a_file_outside_the_drafts_is_refused(self, draft, tmp_path):
        other = tmp_path / "x.md"
        other.write_text("x", encoding="utf-8")
        with pytest.raises(dossier.DossierError):
            build_figure_list(other)

    def test_with_no_figures_folder_there_is_nothing(self, draft):
        (draft.parent / "figures").rmdir()
        draft.write_text("# A\n", encoding="utf-8")
        payload = build_figure_list(draft)
        assert (payload["figures"], payload["missing"]) == ([], [])


class TestTheHouseStyle:
    @pytest.mark.parametrize(
        ("text", "sync", "said"),
        [
            (PICTURE, "missing", "The house style is not in this figure yet."),
            ("no picture", "no-picture", "This file holds no picture."),
        ],
    )
    def test_its_state_in_words(self, draft, text, sync, said):
        drawn(draft, text=text)
        (found,) = listed(draft)
        assert (found["sync"], found["said"]) == (sync, said)

    def test_an_edited_block_and_a_file_that_is_not_text(self, draft):
        path = drawn(draft, text=load_house().text.replace("0.95pt", "0.9pt", 1) + PICTURE)
        assert listed(draft)[0]["said"] == (
            "Someone edited the house style in this figure, so an update leaves it as it is."
        )
        path.write_bytes(b"\xff\xfe\xff")
        assert listed(draft)[0]["said"] == "It was not checked: not UTF-8."


class TestThePicture:
    def test_it_is_named_while_it_is_of_the_figure_as_it_is(self, draft, fake_tex):
        path = drawn(draft)
        look(path)
        first = listed(draft)[0]
        assert first["look"] == "content/rendered/dt/figures/flow.look.png"
        path.write_text(PICTURE, encoding="utf-8")
        assert listed(draft)[0]["look"] is None
        look(path)
        again = listed(draft)[0]
        assert again["look"] == first["look"]
        assert len({None, first["look_digest"], again["look_digest"]}) == 3


class TestWhatCannotBeRead:
    @pytest.fixture
    def locked(self, monkeypatch):
        names = set()

        def guarded(read):
            def reading(path, *args, **kwargs):
                if path.name in names:
                    raise PermissionError(13, "Permission denied", str(path))
                return read(path, *args, **kwargs)

            return reading

        for name in ("read_text", "read_bytes"):
            monkeypatch.setattr(Path, name, guarded(getattr(Path, name)))
        return names

    def test_a_figure_is_said_to_be_unreadable_in_its_row(self, draft, locked):
        drawn(draft)
        drawn(draft, "gone")
        locked.add("flow.tex")
        found = {each["name"]: (each["sync"], each["said"]) for each in listed(draft)}
        assert found == {
            "figures/flow": ("skipped", "It could not be read: Permission denied."),
            "figures/gone": ("current", "The house style is up to date."),
        }

    def test_another_draft_is_skipped(self, draft, locked):
        drawn(draft)
        drawn(draft, "theirs")
        other = draft.with_name("other.md")
        other.write_text("<!-- figure: figures/theirs -->\n", encoding="utf-8")
        locked.add("other.md")
        assert [each["name"] for each in listed(draft)] == ["figures/flow", "figures/theirs"]


class TestTheConventions:
    def test_a_draft_with_no_genre_is_not_offered_them(self, draft):
        assert build_figure_list(draft)["conventions"] == {
            "name": None,
            "offered": False,
            "said": "A survey, a thesis chapter or a textbook chapter can use them.",
        }

    def test_a_survey_can_switch_them_on(self, draft):
        dossier.init(draft, "survey")
        assert build_figure_list(draft)["conventions"] == {
            "name": None,
            "offered": True,
            "said": "This draft does not use them.",
        }

    def test_once_on_it_says_whether_the_agent_has_learnt_any(self, draft):
        dossier.init(draft, "survey")
        switch_on(draft, "survey")
        found = build_figure_list(draft)["conventions"]
        assert found["name"] == "figure-conventions.md" and not found["offered"]
        assert found["said"] == "Switched on. The agent has not learnt any yet."
        path = dossier.dossier_dir(draft) / "figure-conventions.md"
        path.write_text(path.read_text("utf-8") + "\n## 1. First\n\nx\n", encoding="utf-8")
        said = build_figure_list(draft)["conventions"]["said"]
        assert said == "Learnt from the source figures of 1 section."


@pytest.mark.skipif(os.name == "nt", reason="needs a symlink")
def test_a_link_out_of_the_drafts_folder_is_not_listed(draft, tmp_path):
    (tmp_path / "x.tex").write_text(PICTURE, encoding="utf-8")
    (draft.parent / "figures" / "flow.tex").symlink_to(tmp_path / "x.tex")
    assert listed(draft) == []
