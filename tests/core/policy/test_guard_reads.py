import json
import shutil
import sys

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.draft_diff._command import _baseline, build_diff
from chitragupta.core.policy import guard, scope
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import WriteScopeRefused
from tests.core.policy.test_guard_draft import A, B, BOUND, NONCE, SAMPLE, _roots

FIGURE = "content/drafts/dt-overview/figures/flow.tex"
READS = [
    ("draft dossier sections", "draft", A),
    ("draft style", "drafts", [A, B]),
    ("figure check", "figure", FIGURE),
]


@pytest.fixture
def sample(isolated_config, tmp_path, monkeypatch):
    shutil.copytree(SAMPLE / "content", config.CONTENT_DIR, dirs_exist_ok=True)
    figures = tmp_path / "content" / "drafts" / "dt-overview" / "figures"
    figures.mkdir()
    (figures / "flow.tex").write_text("\\begin{tikzpicture}\\end{tikzpicture}\n", "utf-8")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    return tmp_path


def _outside(tmp_path_factory):
    path = tmp_path_factory.mktemp("outside") / "private.md"
    path.write_text("# Private\n", encoding="utf-8")
    return str(path)


def _with(value, stray):
    return [*value, stray] if isinstance(value, list) else stray


@pytest.mark.parametrize("held", [READ, BOUND], ids=["read", "draft"])
@pytest.mark.parametrize(("verb", "name", "value"), READS)
def test_a_read_of_a_file_under_content_is_admitted_and_files_nothing(
    sample, held, verb, name, value
):
    with scope.override(held), guard.admit(verb, {name: value}, _roots):
        assert not guard.files()


@pytest.mark.parametrize("held", [READ, BOUND], ids=["read", "draft"])
@pytest.mark.parametrize(("verb", "name", "value"), READS)
@pytest.mark.parametrize("stray", ["outside", "config.toml", "papers/x.md", "content/../.env"])
def test_a_read_of_a_file_outside_content_is_refused_under_a_scope(
    sample, tmp_path_factory, held, verb, name, value, stray
):
    stray = _outside(tmp_path_factory) if stray == "outside" else stray
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(held), guard.admit(verb, {name: _with(value, stray)}, _roots):
            pass
    message = str(refused.value)
    assert f"`{verb}` would read `{stray}` (its `{name}`)" in message
    assert "content" in message and "approve exactly this command" in message


@pytest.mark.parametrize(("verb", "name", "value"), READS)
def test_a_read_through_a_link_out_of_content_is_refused(
    sample, tmp_path_factory, verb, name, value
):
    link = sample / "content" / "drafts" / "dt-overview" / "linked.md"
    link.symlink_to(_outside(tmp_path_factory))
    with pytest.raises(WriteScopeRefused):
        with scope.override(READ), guard.admit(verb, {name: _with([], str(link))}, _roots):
            pass


@pytest.mark.parametrize(("verb", "name", "value"), READS)
def test_a_person_with_no_scope_reads_a_file_anywhere(sample, tmp_path_factory, verb, name, value):
    stray = _outside(tmp_path_factory)
    with guard.admit(verb, {name: _with(value, stray)}, _roots):
        assert guard.files()


def test_sections_of_an_outside_file_runs_for_a_person_and_not_under_a_scope(
    sample, tmp_path_factory
):
    stray = _outside(tmp_path_factory)
    assert build_dossier_sections(stray)["sections"]
    with pytest.raises(WriteScopeRefused):
        build_dossier_sections(stray, write_scope=READ)


def test_a_one_shot_entry_admits_the_read_it_names_once(sample, scope_file, monkeypatch):
    argv = ["-m", "chitragupta.draft", "style", "/etc/hostname"]
    monkeypatch.setattr(sys, "orig_argv", ["python", *argv])
    scope_file.write_text(f"read\nonce {NONCE} {json.dumps(argv)}\n", encoding="utf-8")
    with guard.admit("draft style", {"drafts": ["/etc/hostname"]}, _roots):
        assert not guard.files()
    with pytest.raises(WriteScopeRefused):
        with guard.admit("draft style", {"drafts": ["/etc/hostname"]}, _roots):
            pass


@pytest.mark.parametrize("output_format", ["md", "pdf"])
@pytest.mark.parametrize(
    "against",
    [
        None,
        "2",
        "sent to supervisor",
        "002-sent-to-supervisor",
        "content/dossiers/dt-overview/survey/scope.md",
        A,
    ],
)
def test_a_diff_against_a_snapshot_or_the_drafts_own_file_is_admitted(
    sample, output_format, against
):
    arguments = {"draft": A, "against": against, "output_format": output_format}
    with scope.override(BOUND), guard.admit("draft diff", arguments, _roots):
        assert guard.files()


@pytest.mark.parametrize("output_format", ["md", "pdf"])
@pytest.mark.parametrize("against", ["outside", "config.toml", B, "content/../config.toml"])
def test_a_diff_against_a_file_off_the_bound_draft_is_refused(
    sample, tmp_path_factory, output_format, against
):
    (sample / "config.toml").write_text("", encoding="utf-8")
    against = _outside(tmp_path_factory) if against == "outside" else against
    arguments = {"draft": A, "against": against, "output_format": output_format}
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(BOUND), guard.admit("draft diff", arguments, _roots):
            pass
    message = str(refused.value)
    assert f"`{against}` (its `against`)" in message and "snapshot" in message


def test_a_person_with_no_scope_diffs_against_a_file_anywhere(sample, tmp_path_factory):
    arguments = {"draft": A, "against": _outside(tmp_path_factory), "output_format": "md"}
    with guard.admit("draft diff", arguments, _roots):
        assert guard.files()


def test_only_the_three_read_verbs_that_open_any_file_are_held():
    assert sorted(guard.READS) == ["draft dossier sections", "draft style", "figure check"]


def test_a_diff_against_an_outside_file_runs_for_a_person_and_not_under_the_draft_scope(
    sample, tmp_path_factory
):
    stray = _outside(tmp_path_factory)
    with pytest.raises(WriteScopeRefused):
        build_diff(A, against=stray, write_scope=BOUND)
    assert not (sample / "content" / "review" / "dt-overview" / "survey.diff").exists()
    assert "# Private" in _baseline(sample / A, stray).text
