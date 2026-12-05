import json
import os
import shutil
import sys
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.policy import binding, guard, rows, scope
from chitragupta.core.policy.draft_paths import Roots
from chitragupta.core.policy.scope import Scope
from chitragupta.core.refusals import WriteScopeRefused
from tests.core.policy.test_guard import _call, _snapshot
from tests.conftest import REPO_ROOT

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
A = "content/drafts/dt-overview/survey.md"
B = "content/drafts/twin-basics/ch-staleness.md"
BOUND = Scope(A)
NONCE = "7f3c9a2e41d0b6e8"
WRITE_ROWS = [rows.BY_NUMBER[number] for number in sorted(binding.ROLES)]
FILING_ROWS = [row for row in WRITE_ROWS if not row.unfiled_under_read]


@pytest.fixture
def project(isolated_config, tmp_path, monkeypatch):
    shutil.copytree(SAMPLE / "content", config.CONTENT_DIR, dirs_exist_ok=True)
    for draft in (A, B):
        figures = tmp_path / draft.rsplit("/", 1)[0] / "figures"
        figures.mkdir()
        (figures / "flow.tex").write_text("\\begin{tikzpicture}\\end{tikzpicture}\n", "utf-8")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    return tmp_path


def _roots():
    return Roots(
        config.PROJECT_ROOT,
        config.DRAFTS_DIR,
        config.DOSSIERS_DIR,
        config.RENDERED_DIR,
        config.REVIEW_DIR,
    )


def _figures(draft):
    return f"{draft.rsplit('/', 1)[0]}/figures"


def _value(role, draft):
    return {
        "draft": draft,
        "draft_if_set": draft,
        "figures_dir": _figures(draft),
        "figure": f"{_figures(draft)}/flow.tex",
        "figure_paths": [_figures(draft)],
    }.get(role)


def _for(row, values, draft):
    placed = {name: _value(role, draft) for name, role in binding.ROLES[row.number].items()}
    return {**values, **{name: value for name, value in placed.items() if value is not None}}


@pytest.mark.parametrize("row", WRITE_ROWS, ids=lambda row: f"row{row.number}")
def test_each_write_row_is_admitted_for_the_bound_draft(registry, project, row):
    _, values = _call(registry, row)
    with scope.override(BOUND), guard.admit(row.verb, _for(row, values, A), _roots):
        assert guard.files()


@pytest.mark.parametrize("row", FILING_ROWS, ids=lambda row: f"row{row.number}")
def test_each_write_row_through_its_builder_is_refused_for_another_draft(registry, project, row):
    build, values = _call(registry, row)
    before = _snapshot(project)
    with pytest.raises(WriteScopeRefused) as refused:
        build(**_for(row, values, B), write_scope=BOUND)
    assert _snapshot(project) == before
    message = str(refused.value)
    assert f"`{row.verb}" in message and f"may write only `{A}`" in message
    assert "twin-basics" in message or "no `" in message


def test_the_refusal_names_the_argument_and_the_draft_to_choose(project):
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(BOUND), guard.admit("draft render", {"input_path": B}, _roots):
            pass
    assert str(refused.value) == (
        f"`draft render` would write to `{B}` (its `input_path`), and this conversation "
        f"may write only `{A}` and its paths. Ask the person to choose that draft in the "
        "top bar, or to approve exactly this command."
    )


@pytest.mark.parametrize(
    "output_dir, admitted",
    [
        (None, True),
        ("content/rendered/dt-overview", True),
        ("content/rendered", False),
        ("x", False),
        ("../x", False),
        ("papers/x", False),
        ("content/rendered/twin-basics", False),
    ],
)
def test_an_output_directory_must_be_the_rendered_mirror(project, output_dir, admitted):
    arguments = {"input_path": A, "output_dir": output_dir}
    if admitted:
        with scope.override(BOUND), guard.admit("draft render", arguments, _roots):
            assert guard.files()
        return
    with pytest.raises(WriteScopeRefused, match="its `output_dir`"):
        with scope.override(BOUND), guard.admit("draft render", arguments, _roots):
            pass


@pytest.mark.parametrize("paths", [[], None, ["content/drafts"], [_figures(A), _figures(B)]])
def test_figure_sync_must_name_the_bound_drafts_figures(project, paths):
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(BOUND), guard.admit("figure sync", {"paths": paths}, _roots):
            pass
    assert "`figure sync`" in str(refused.value)


def test_figure_sync_with_no_path_says_to_name_one(project):
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(BOUND), guard.admit("figure sync", {"paths": []}, _roots):
            pass
    assert str(refused.value) == (
        f"`figure sync` with no `paths` would write beyond `{A}`, the one draft this "
        "conversation may write. Name that draft's own path."
    )


def test_figure_new_into_another_drafts_directory_writes_nothing(registry, project):
    build, _ = _call(registry, rows.BY_NUMBER[93])
    before = _snapshot(project)
    with pytest.raises(WriteScopeRefused):
        build(_figures(B), "loop", "pipeline", write_scope=BOUND)
    assert _snapshot(project) == before
    payload = build(Path(_figures(A)), "loop", "pipeline", write_scope=BOUND)
    assert (project / _figures(A) / "loop.tex").is_file() and payload


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_symlinked_topic_directory_binds_where_it_lands(project):
    alias = project / "content" / "drafts" / "alias"
    os.symlink(project / "content" / "drafts" / "dt-overview", alias)
    os.symlink(project / B, project / "content" / "drafts" / "dt-overview" / "link.md")
    with (
        scope.override(BOUND),
        guard.admit("draft render", {"input_path": "content/drafts/alias/survey.md"}, _roots),
    ):
        assert guard.files()
    with pytest.raises(WriteScopeRefused):
        with (
            scope.override(BOUND),
            guard.admit(
                "draft render", {"input_path": "content/drafts/dt-overview/link.md"}, _roots
            ),
        ):
            pass


def test_a_snapshot_of_the_bound_draft_runs_through_its_builder(registry, project):
    build, _ = _call(registry, rows.BY_NUMBER[16])
    payload = build(A, "bind", write_scope=BOUND)
    assert payload["verb"] == "draft dossier snapshot"
    versions = project / "content" / "dossiers" / "dt-overview" / "survey" / "versions"
    assert len(list(versions.iterdir())) == 1


def test_nested_aids_pass_under_the_bound_drafts_baseline(project):
    with (
        scope.override(BOUND),
        guard.admit("review agenda", {"draft": A, "baseline": "b.json"}, _roots),
    ):
        for aid in ("review coverage", "review support"):
            with guard.admit(aid, {"draft": B, "write": True}, _roots):
                assert guard.files()


@pytest.mark.parametrize("verb", ["review provenance", "review agenda", "review digest"])
def test_an_always_filing_aid_for_another_draft_files_nothing_and_is_not_refused(project, verb):
    with scope.override(BOUND), guard.admit(verb, {"draft": B}, _roots):
        assert not guard.files()


def test_a_human_only_mode_on_the_bound_draft_is_still_refused(project):
    arguments = {"draft": A, "accept": ["1"]}
    with pytest.raises(WriteScopeRefused, match="does not cover it"):
        with scope.override(BOUND), guard.admit("review agenda", arguments, _roots):
            pass


def test_a_draft_scope_the_roots_cannot_place_admits_nothing(project):
    elsewhere = Scope("content/drafts/nowhere/x.md")

    def roots():
        return Roots(project, project / "other", project, project, project)

    with pytest.raises(WriteScopeRefused, match="does not cover it"):
        with scope.override(elsewhere), guard.admit("draft render", {"input_path": A}, roots):
            pass


def test_a_one_shot_entry_still_admits_its_exact_words_for_another_draft(
    project, scope_file, monkeypatch
):
    argv = ["-m", "chitragupta.draft", "render", B]
    monkeypatch.setattr(sys, "orig_argv", ["python", *argv])
    scope_file.write_text(f"draft:{A}\nonce {NONCE} {json.dumps(argv)}\n", encoding="utf-8")
    with guard.admit("draft render", {"input_path": B}, _roots):
        assert guard.files()
    assert Path(f"{scope_file}.used-{NONCE}").is_file()


@pytest.mark.parametrize("arguments", [{"input_path": B}, {"input_path": "papers/x.md"}])
def test_under_a_bound_draft_a_render_of_anything_else_is_refused(project, arguments):
    with pytest.raises(WriteScopeRefused):
        with scope.override(BOUND), guard.admit("draft render", arguments, _roots):
            pass
