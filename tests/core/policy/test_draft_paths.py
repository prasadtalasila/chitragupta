import os
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.draft_diff._command import _review_dir
from chitragupta.core.draft.render_output._figures import resolve_sibling
from chitragupta.core.draft.render_output._paths import output_dir_for
from chitragupta.core.policy import draft_paths
from chitragupta.core.policy.draft_paths import Roots

DRAFTS = [
    "content/drafts/survey.md",
    "content/drafts/rag/survey.md",
    "content/drafts/thesis/ch-2.tex",
    "content/drafts/dt-book/part-1/sec-1.md",
]


def _roots(root):
    content = root / "content"
    return Roots(
        root=root,
        drafts=content / "drafts",
        dossiers=content / "dossiers",
        rendered=content / "rendered",
        review=content / "review",
    )


@pytest.fixture
def roots(isolated_config, tmp_path):
    return _roots(tmp_path)


def _real(path):
    return Path(os.path.realpath(path))


@pytest.mark.parametrize("draft", DRAFTS)
def test_the_paths_match_the_cores_own_rules(roots, tmp_path, draft):
    path = tmp_path / draft
    path.parent.mkdir(parents=True)
    path.write_text("# A draft\n", encoding="utf-8")
    (path.parent / "figures").mkdir()
    (path.parent / "figures" / "flow.tex").write_text("x", encoding="utf-8")
    found = draft_paths.of(roots, draft)
    assert found.draft == _real(path)
    assert found.dossier == _real(dossier_dir(path))
    assert found.rendered == _real(output_dir_for(path))
    assert found.review == _real(_review_dir(path))
    assert found.figures == _real(resolve_sibling(path.parent, "figures/flow.tex").parent)
    assert config.DRAFTS_DIR == roots.drafts


def test_a_draft_resolving_outside_the_drafts_directory_has_no_paths(roots, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (tmp_path / "content" / "drafts").mkdir(parents=True)
    try:
        os.symlink(elsewhere, tmp_path / "content" / "drafts" / "rag")
    except OSError:
        pytest.skip("no symbolic link here")
    assert draft_paths.of(roots, "content/drafts/rag/survey.md") is None


@pytest.fixture
def paths(tmp_path):
    return draft_paths.of(_roots(tmp_path), "content/drafts/rag/survey.md")


@pytest.mark.parametrize(
    "relative",
    [
        "content/drafts/rag/survey.md",
        "content/dossiers/rag/survey/steering.md",
        "content/dossiers/rag/survey/sections.md",
        "content/dossiers/rag/survey/feedback.json",
        "content/dossiers/rag/survey/math.md",
        "content/drafts/rag/figures/flow.tex",
        "content/drafts/rag/figures/flow.txt",
    ],
)
def test_a_file_tool_may_write_the_draft_its_dossier_and_its_figures(paths, tmp_path, relative):
    assert draft_paths.file_writable(paths, _real(tmp_path / relative))


@pytest.mark.parametrize(
    "relative",
    [
        "content/dossiers/rag/survey/outline.md",
        "content/dossiers/rag/survey/OUTLINE.md",
        "content/dossiers/rag/survey/scope.md",
        "content/dossiers/rag/survey/Steering.md",
        "content/dossiers/rag/survey/notes/steering.md",
        "content/dossiers/rag/survey/versions/v1/survey.md",
        "content/dossiers/rag/survey/Versions/v1/survey.md",
        "content/dossiers/rag/survey/carries/20261214-101010-abcd.json",
        "content/dossiers/rag/survey/authorship/labels.json",
        "content/dossiers/rag/survey",
        "content/dossiers/rag/other/steering.md",
        "content/drafts/rag/other.md",
        "content/drafts/rag/figures/flow.pdf",
        "content/drafts/rag/figures/sub/flow.tex",
        "content/rendered/rag/survey.pdf",
        "content/review/rag/survey.agenda.md",
    ],
)
def test_a_file_tool_may_not_write_the_rest(paths, tmp_path, relative):
    assert not draft_paths.file_writable(paths, _real(tmp_path / relative))


@pytest.mark.parametrize(
    "relative, named",
    [
        ("content/drafts/rag/other.md", "content/drafts/rag/other.md"),
        ("content/drafts/ch.tex", "content/drafts/ch.tex"),
        ("content/drafts/rag/figures/flow.tex", None),
        ("content/drafts/rag/notes.txt", None),
        ("content/dossiers/rag/survey/steering.md", None),
    ],
)
def test_a_draft_is_named_as_its_scope_line_would_name_it(tmp_path, relative, named):
    assert draft_paths.draft_named(_roots(tmp_path), _real(tmp_path / relative)) == named


def test_a_path_outside_the_root_names_no_draft(tmp_path):
    assert draft_paths.draft_named(_roots(tmp_path / "project"), _real(tmp_path / "a.md")) is None


def test_a_path_under_content_drafts_is_no_draft_when_the_drafts_live_elsewhere(tmp_path):
    roots = Roots(tmp_path, tmp_path / "text", tmp_path / "d", tmp_path / "r", tmp_path / "v")
    assert draft_paths.draft_named(roots, _real(tmp_path / "content/drafts/a.md")) is None


def _dossier_names():
    from chitragupta.core.draft import dossier
    from chitragupta.core.draft.authorship._files import AUTHORSHIP_DIR
    from chitragupta.core.draft.carry import CARRIES_DIR
    from chitragupta.core.draft.dossier import _versions
    from chitragupta.core.draft.render_output import _math

    named = {value for name, value in vars(dossier).items() if name.endswith("_MD")}
    folders = {_versions.VERSIONS_DIR, CARRIES_DIR, AUTHORSHIP_DIR}
    handed_over = {dossier.FEEDBACK_JSON, dossier.READER_JSON}
    return named | set(dossier.FILES) | folders | {_math.MAPPING_FILENAME} | handed_over


def test_every_dossier_file_the_core_names_is_decided_once():
    decided = [
        draft_paths.FILE_TOOL_DOSSIER,
        draft_paths.ASKING_DOSSIER,
        draft_paths.COMMAND_DOSSIER,
    ]
    assert set().union(*decided) == _dossier_names()
    assert sum(len(names) for names in decided) == len(_dossier_names())
