import hashlib
import json
import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _outline, _picks, _skeleton, _status, dossier_dir
from chitragupta.core.draft.dossier._outline import Pick
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.conftest import REPO_ROOT, run_python, versioned_draft
from tests.webapp._papers import FACTORY, OVERVIEW, SYNC, write

SAMPLE_SURVEY = REPO_ROOT / "docs" / "examples" / "sample-project" / "content" / "drafts"
SURVEY = (SAMPLE_SURVEY / "dt-overview" / "survey.md").read_text(encoding="utf-8")
HEADINGS = [
    "1. Introduction",
    "2. Keeping the twin true",
    "3. Using the state stream",
    "4. Integrating with everything else",
    "5. Gaps",
    "6. Conclusion",
]
MIRRORS = "A digital twin mirrors a physical asset."
OUTLINE = "# Mine\n\n## Failure modes\n\nbrief: why twins drift\n\nqueries:\n- drift\n\n## Gaps\n\nclaim: none\n"


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.fixture
def drafted(isolated_config):
    write((OVERVIEW, SYNC, FACTORY))
    draft = versioned_draft(text=SURVEY)
    dossier.init(draft, "survey")
    return draft


def _outline_path(draft):
    return dossier_dir(draft) / "outline.md"


def _chosen(index=1, key=OVERVIEW):
    from chitragupta.core.draft.paper_passages import paper_passages

    text = paper_passages(key)["passages"][index]["text"]
    return _picks.chosen(key, index, _digest(text))


def test_the_skeleton_is_the_title_and_each_section_heading_without_references(drafted):
    text = _skeleton.skeleton_text(drafted)
    assert text.splitlines() == [
        "# Digital Twins in Operation: a Short Survey of the Sample Corpus",
        "",
        *[line for heading in HEADINGS for line in ("", f"## {heading}")][1:],
    ]
    assert "brief:" not in text and "References" not in text


def test_a_tex_fragments_title_is_its_chapter(isolated_config):
    draft = versioned_draft(
        "trust.tex", (SAMPLE_SURVEY / "dt-overview" / "trust-chapter.tex").read_text("utf-8")
    )
    lines = _skeleton.skeleton_text(draft).splitlines()
    assert lines[0].startswith("# Operational Trust")
    assert lines[2] == "## Research question"


def test_a_draft_with_no_title_takes_its_stem_and_deep_levels_are_capped(isolated_config):
    draft = versioned_draft("notes.md", "### A\n\n#### B\n\n###### C\n\ntext\n")
    assert _skeleton.skeleton_text(draft).splitlines() == [
        "# notes",
        "",
        "## A",
        "",
        "### B",
        "",
        "##### C",
    ]
    assert _skeleton.skeleton_text(versioned_draft("empty.md", "text\n")) == "# empty\n"


def test_the_first_pick_writes_the_skeleton_and_files_the_pick_under_its_section(drafted):
    found = _picks.add_pick(drafted, HEADINGS[1], _chosen())
    assert (found["added"], found["skeleton"], found["section"]) == (True, True, 2)
    lines = _outline_path(drafted).read_text("utf-8").splitlines()
    at = lines.index(f"## {HEADINGS[1]}")
    assert lines[at : at + 4] == [
        "## 2. Keeping the twin true",
        "",
        "picks:",
        f"- `{OVERVIEW}`, p. 1: {MIRRORS}",
    ]
    assert lines[at + 4 : at + 6] == ["", f"## {HEADINGS[2]}"]
    assert found["entry"] == f"- `{OVERVIEW}`, p. 1: {MIRRORS}"


def test_a_second_pick_never_regenerates_and_keeps_the_first_picks_lines(drafted):
    _picks.add_pick(drafted, HEADINGS[1], _chosen())
    before = _outline_path(drafted).read_text("utf-8").splitlines()
    second = _picks.add_pick(drafted, HEADINGS[1], _chosen(3))
    after = _outline_path(drafted).read_text("utf-8").splitlines()
    assert second["skeleton"] is False
    assert [line for line in after if line in before] == before
    assert len(after) == len(before) + 1
    assert after[after.index(f"- `{OVERVIEW}`, p. 1: {MIRRORS}") + 1].startswith(
        f"- `{OVERVIEW}`, p. 2: A digital twin is more"
    )


def test_an_existing_outline_keeps_every_line_and_gains_a_missing_heading_at_the_end(drafted):
    _outline_path(drafted).write_text(OUTLINE, encoding="utf-8")
    first = _picks.add_pick(drafted, "Failure modes", _chosen())
    second = _picks.add_pick(drafted, "Missing one", _chosen())
    text = _outline_path(drafted).read_text("utf-8")
    original = OUTLINE.splitlines(keepends=True)
    kept = iter(text.splitlines(keepends=True))
    assert all(line in kept for line in original)
    assert (first["section"], second["section"]) == (1, 3)
    assert text.endswith(f"## Missing one\n\npicks:\n- `{OVERVIEW}`, p. 1: {MIRRORS}\n")
    assert "\n- drift\n\npicks:\n" in text


def test_a_last_line_with_no_newline_is_kept_and_a_heading_in_a_comment_is_not_a_section(drafted):
    _outline_path(drafted).write_text("<!--\n## Hidden\n-->\n## Hidden\nclaim: x", encoding="utf-8")
    _picks.add_pick(drafted, "Hidden", _chosen())
    assert _outline_path(drafted).read_text("utf-8") == (
        f"<!--\n## Hidden\n-->\n## Hidden\nclaim: x\n\npicks:\n- `{OVERVIEW}`, p. 1: {MIRRORS}\n"
    )
    _outline_path(drafted).write_text("<!-- a -->\n## Other\nclaim: x", encoding="utf-8")
    _picks.add_pick(drafted, "New", _chosen())
    assert (
        _outline_path(drafted)
        .read_text("utf-8")
        .endswith("claim: x\n\n## New\n\npicks:\n" + f"- `{OVERVIEW}`, p. 1: {MIRRORS}\n")
    )


def test_a_pick_already_in_its_section_adds_nothing(drafted):
    _picks.add_pick(drafted, HEADINGS[0], _chosen())
    before = _outline_path(drafted).read_bytes()
    again = _picks.add_pick(drafted, HEADINGS[0], _chosen())
    assert (again["added"], again["section"]) == (False, 1)
    assert _outline_path(drafted).read_bytes() == before


def test_a_multi_line_passage_is_one_line_with_its_words_in_order(drafted):
    pick = _chosen(2)
    assert pick.span == "| kind | scope | | - | - | | model | asset |"
    assert pick.page == 2


@pytest.mark.parametrize(
    "key, index, digest, refusal",
    [
        (OVERVIEW, 9, None, NotFound),
        (OVERVIEW, -1, None, NotFound),
        (OVERVIEW, 1, "0" * 64, Conflict),
        (FACTORY, 0, None, UsageRefused),
        ("not_in_the_ledger", 0, "0" * 64, NotFound),
    ],
)
def test_a_pick_the_ledger_cannot_back_is_refused(drafted, key, index, digest, refusal):
    from chitragupta.core.draft.paper_passages import paper_passages

    if digest is None:
        passages = paper_passages(key)["passages"]
        digest = _digest(passages[index]["text"]) if 0 <= index < len(passages) else "0" * 64
    with pytest.raises(refusal):
        _picks.chosen(key, index, digest)


def test_with_no_dossier_or_no_draft_a_pick_is_refused_and_nothing_written(isolated_config):
    bare = versioned_draft("bare.md", "# Bare\n\n## One\n")
    with pytest.raises(NotFound, match="^No dossier for "):
        _picks.add_pick(bare, "One", Pick("k_1", 1, "x"))
    dossier.init(bare, "survey")
    bare.unlink()
    with pytest.raises(Conflict, match="no outline and no draft"):
        _picks.add_pick(bare, "One", Pick("k_1", 1, "x"))
    assert not _outline_path(bare).exists()


def test_the_targets_list_the_skeletons_sections_then_the_outlines(drafted):
    targets = _picks.pick_targets(drafted)
    assert (targets["dossier"], targets["outline_exists"], targets["draft_exists"]) == (
        True,
        False,
        True,
    )
    assert [s["heading"] for s in targets["sections"]] == HEADINGS
    assert targets["sections"][0] == {
        "number": 1,
        "heading": HEADINGS[0],
        "picks": 0,
        "in_outline": False,
        "in_draft": True,
    }
    _picks.add_pick(drafted, "Elsewhere", _chosen())
    targets = _picks.pick_targets(drafted)
    assert targets["sections"][-1] == {
        "number": 7,
        "heading": "Elsewhere",
        "picks": 1,
        "in_outline": True,
        "in_draft": False,
    }


def test_the_targets_of_a_draft_with_neither_outline_nor_file_are_empty(isolated_config):
    gone = versioned_draft("gone.md")
    gone.unlink()
    targets = _picks.pick_targets(gone)
    assert (targets["dossier"], targets["draft_exists"], targets["sections"]) == (False, False, [])


def test_the_files_with_no_dossier_are_listed_and_figures_are_not(drafted, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    folder = drafted.parent
    (folder / "notes.md").write_text("# Notes\n", encoding="utf-8")
    (folder / "figures").mkdir()
    (folder / "figures" / "flow.tex").write_text("x", encoding="utf-8")
    (folder / "data.csv").write_text("x", encoding="utf-8")
    assert _picks.undossiered() == ["content/drafts/dt/notes.md"]


def test_status_reports_a_pick_under_a_lost_heading_and_a_key_the_ledger_lost(drafted):
    _picks.add_pick(drafted, HEADINGS[0], _chosen())
    _outline_path(drafted).write_text(
        _outline_path(drafted).read_text("utf-8")
        + "\n## Gone\n\npicks:\n- `sample_gone_2020`, p. ?: x\n",
        encoding="utf-8",
    )
    report = _status.status(drafted)
    assert report.picks == {
        "total": 2,
        "sections": 2,
        "orphaned": [{"heading": "Gone", "citekey": "sample_gone_2020", "page": None}],
        "absent": ["sample_gone_2020"],
    }


def test_status_with_no_draft_reports_no_orphan(drafted):
    _picks.add_pick(drafted, "Anything", _chosen())
    drafted.unlink()
    assert _status.status(dossier_dir(drafted)).picks["orphaned"] == []


def test_the_outline_reads_picks_and_reports_a_malformed_one():
    parsed = _outline.parse(
        "## A\n\npicks:\n- `k_1`, p. 4: one\n- `k_2`, p. ?: two\n\n## B\n\npicks:\n- k_3 p. 1: x\n\n## C\n"
    )
    assert parsed.sections["A"].picks == [Pick("k_1", 4, "one"), Pick("k_2", None, "two")]
    assert [(p.heading, p.problem) for p in parsed.problems] == [
        ("B", "picks: expects - `<citekey>`, p. <page or ?>: <span>, not '- k_3 p. 1: x'"),
        ("B", "nothing declared: no brief:, claim: or picks:"),
        ("C", "nothing declared: no brief:, claim: or picks:"),
    ]


def test_the_skeleton_command_writes_it_once_and_refuses_after(drafted):
    built = _skeleton.build_dossier_skeleton(str(drafted))
    assert built["title"].startswith("Digital Twins in Operation")
    assert [s["heading"] for s in built["sections"]] == HEADINGS
    with pytest.raises(Conflict, match="is never regenerated"):
        _skeleton.build_dossier_skeleton(str(drafted))


def test_the_skeleton_command_refuses_a_missing_draft_or_dossier(isolated_config):
    bare = versioned_draft("bare.md", "# Bare\n")
    with pytest.raises(NotFound, match="^No dossier for "):
        _skeleton.build_dossier_skeleton(str(bare))
    with pytest.raises(NotFound, match="^No such draft"):
        _skeleton.build_dossier_skeleton(str(bare.with_name("none.md")))


def test_the_cli_prints_the_skeleton_and_its_refusal(tmp_path):
    project = tmp_path / "sample"
    shutil.copytree(REPO_ROOT / "docs" / "examples" / "sample-project", project)
    command = [
        "-m",
        "chitragupta.draft",
        "dossier",
        "skeleton",
        "content/drafts/dt-overview/survey.md",
    ]
    first = run_python(*command, cwd=project)
    assert first.returncode == 0, first.stderr
    assert first.stdout.splitlines()[1:] == [f"  ## {heading}" for heading in HEADINGS]
    again = run_python(*command, "--json", cwd=project)
    assert again.returncode == 1
    assert json.loads(again.stdout)["refusal"]["reason"] == "conflict"
