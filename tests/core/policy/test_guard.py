import hashlib
import inspect
import json
import shutil
import sys
from pathlib import Path

import pytest

from chitragupta.core import config, review, results
from chitragupta.core.invocation import Flag, Option
from chitragupta.core.policy import guard, rows, scope
from chitragupta.core.policy.scope import READ, UNRESTRICTED, Scope
from chitragupta.core.refusals import WriteScopeRefused
from tests.conftest import REPO_ROOT, content_draft

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
UNREGISTERED = {"init", "install", "webapp"}
DRAFT_SCOPE = Scope(draft="content/drafts/dt-overview/survey.md")
REFUSED_ROWS = [
    row
    for row in rows.ROWS
    if row.tier != 1
    and not row.unfiled_under_read
    and row.verb not in UNREGISTERED
    and not row.refused
]
NONCE = "7f3c9a2e41d0b6e8"
COVERAGE_ARGV = ["-m", "chitragupta.review", "coverage", "a.md", "--wri"]


@pytest.fixture
def project(tmp_path, monkeypatch):
    copy = tmp_path / "sample-project"
    shutil.copytree(SAMPLE, copy)
    monkeypatch.chdir(copy)
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    return copy


def _snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.is_dir()
        or hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
    }


def _value(argument):
    if isinstance(argument, Flag):
        return True
    if isinstance(argument, Option) and argument.kind in ("append", "words", "csv"):
        return ["x"]
    return "x"


def _call(registry, row):
    invocation = results.INVOCATIONS[row.verb]
    arguments = {argument.name: argument for argument in invocation.arguments}
    named = {*row.when, *row.when_any[:1]}
    build = next(
        found for found in registry[row.verb] if named <= set(inspect.signature(found).parameters)
    )
    values = {}
    for name, parameter in inspect.signature(build).parameters.items():
        if name in row.when:
            wanted = row.when[name]
            values[name] = _value(arguments[name]) if wanted is True else wanted
        elif name in named:
            values[name] = _value(arguments[name])
        elif parameter.default is inspect.Parameter.empty:
            values[name] = "x"
    return build, values


def _once(path, words, nonce=NONCE, first="read"):
    path.write_text(f"{first}\nonce {nonce} {json.dumps(words)}\n", encoding="utf-8")


@pytest.mark.parametrize("write_scope", [READ, DRAFT_SCOPE], ids=["read", "draft"])
@pytest.mark.parametrize("row", REFUSED_ROWS, ids=lambda row: f"row{row.number}")
def test_each_write_row_refuses_through_its_builder_before_writing(
    registry, project, row, write_scope
):
    build, values = _call(registry, row)
    before = _snapshot(project)
    with pytest.raises(WriteScopeRefused) as refused:
        build(**values, write_scope=write_scope)
    assert _snapshot(project) == before
    assert row.verb in str(refused.value)
    assert refused.value.envelope["verb"] == row.verb


@pytest.mark.parametrize("row", REFUSED_ROWS, ids=lambda row: f"row{row.number}")
def test_each_write_row_refuses_under_a_read_scope_file(registry, project, scope_file, row):
    scope_file.write_text("read\n", encoding="utf-8")
    build, values = _call(registry, row)
    with pytest.raises(WriteScopeRefused):
        build(**values)


def test_the_message_names_the_mode_and_the_scope():
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(READ), guard.admit("review coverage", {"write": True}):
            pass
    message = str(refused.value)
    assert "`review coverage --write`" in message and "may only read" in message
    assert refused.value.REASON == "write_scope" and refused.value.http_status == 403
    assert refused.value.exit_code == 1


def test_the_message_under_a_draft_scope_names_the_draft():
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(DRAFT_SCOPE), guard.admit("draft render", {}):
            pass
    assert "`draft render`" in str(refused.value)
    assert DRAFT_SCOPE.draft in str(refused.value)


def test_a_mode_selected_by_several_flags_names_them_all():
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(READ), guard.admit("draft registry build", {"notation": True}):
            pass
    assert "--glossary/--notation/--index" in str(refused.value)


def test_an_always_denied_row_says_a_person_runs_it():
    with pytest.raises(WriteScopeRefused) as refused:
        with scope.override(READ), guard.admit("corpus sync", {}):
            pass
    assert "`corpus sync`" in str(refused.value) and "person" in str(refused.value)


@pytest.mark.parametrize("verb, arguments", [("draft gate", {}), ("figure sync", {"check": True})])
def test_a_read_row_is_admitted_under_read(verb, arguments):
    with scope.override(READ), guard.admit(verb, arguments):
        assert not guard.files()


@pytest.mark.parametrize("row", REFUSED_ROWS, ids=lambda row: f"row{row.number}")
def test_every_row_is_admitted_unrestricted(row):
    with guard.admit(row.verb, {**row.when, **dict.fromkeys(row.when_any, True)}):
        assert guard.files()


def test_files_outside_a_run_follows_the_scope(scope_file, monkeypatch):
    assert not guard.files()
    monkeypatch.delenv(scope.VARIABLE)
    assert guard.files()


def _aid_draft(isolated_config, monkeypatch):
    draft = content_draft(isolated_config, "drafts/t/survey.md")
    draft.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
    from chitragupta.core.review import agenda

    monkeypatch.setattr(
        agenda._sources.style_check,
        "check",
        lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
    )
    return draft


def _aid_builders():
    from chitragupta.core.review import agenda, citation_provenance, verbatim_digest

    return {
        "provenance": citation_provenance.build_provenance,
        "agenda": agenda.build_agenda,
        "digest": verbatim_digest.build_digest,
    }


@pytest.mark.usefixtures("ledger_con")
@pytest.mark.parametrize("aid", ["provenance", "agenda", "digest"])
def test_an_always_filing_aid_under_read_files_nothing(isolated_config, monkeypatch, aid):
    draft = _aid_draft(isolated_config, monkeypatch)
    payload = _aid_builders()[aid](draft, formats=["md"], write_scope=READ)
    assert payload["written"] == {}
    assert not config.REVIEW_DIR.exists()


@pytest.mark.usefixtures("ledger_con")
@pytest.mark.parametrize("aid", ["provenance", "agenda", "digest"])
def test_an_always_filing_aid_unrestricted_still_files(isolated_config, monkeypatch, aid):
    draft = _aid_draft(isolated_config, monkeypatch)
    payload = _aid_builders()[aid](draft, formats=["md"])
    assert set(payload["written"]) == {"md", "json"}
    assert review.report_path(draft, aid, "json").is_file()


def test_a_one_shot_entry_admits_once_and_refuses_its_second_use(scope_file, monkeypatch):
    monkeypatch.setattr(sys, "orig_argv", ["python", *COVERAGE_ARGV])
    _once(scope_file, COVERAGE_ARGV)
    with guard.admit("review coverage", {"write": True}):
        assert guard.files()
    assert Path(f"{scope_file}.used-{NONCE}").is_file()
    with pytest.raises(WriteScopeRefused):
        with guard.admit("review coverage", {"write": True}):
            pass


def test_two_entries_for_one_command_admit_it_twice(scope_file, monkeypatch):
    monkeypatch.setattr(sys, "orig_argv", ["python", *COVERAGE_ARGV])
    other = "0123456789abcdef"
    entries = [f"once {nonce} {json.dumps(COVERAGE_ARGV)}" for nonce in (NONCE, other)]
    scope_file.write_text("\n".join(["read", *entries]) + "\n", encoding="utf-8")
    for _ in range(2):
        with guard.admit("review coverage", {"write": True}):
            pass
    with pytest.raises(WriteScopeRefused):
        with guard.admit("review coverage", {"write": True}):
            pass


def test_a_one_shot_entry_for_other_words_admits_nothing(scope_file, monkeypatch):
    monkeypatch.setattr(sys, "orig_argv", ["python", *COVERAGE_ARGV, "--k", "3"])
    _once(scope_file, COVERAGE_ARGV)
    with pytest.raises(WriteScopeRefused):
        with guard.admit("review coverage", {"write": True}):
            pass
    assert not Path(f"{scope_file}.used-{NONCE}").exists()


def test_a_one_shot_entry_whose_marker_cannot_be_made_admits_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "orig_argv", ["python", *COVERAGE_ARGV])
    missing = tmp_path / "gone" / "scope-0123456789abcdef"
    loaded = scope.parse(f"read\nonce {NONCE} {json.dumps(COVERAGE_ARGV)}\n", str(missing))
    with pytest.raises(WriteScopeRefused):
        with scope.override(loaded), guard.admit("review coverage", {"write": True}):
            pass


def test_a_one_shot_entry_with_no_file_admits_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "orig_argv", ["python", *COVERAGE_ARGV])
    loaded = scope.parse(f"read\nonce {NONCE} {json.dumps(COVERAGE_ARGV)}\n")
    with pytest.raises(WriteScopeRefused):
        with scope.override(loaded), guard.admit("review coverage", {"write": True}):
            pass
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("verb, arguments", [("corpus sync", {}), ("enrich", {})])
def test_tier_3_is_refused_despite_a_one_shot_entry(scope_file, monkeypatch, verb, arguments):
    argv = ["-m", "chitragupta.corpus", "sync"]
    monkeypatch.setattr(sys, "orig_argv", ["python", *argv])
    _once(scope_file, argv)
    with pytest.raises(WriteScopeRefused):
        with guard.admit(verb, arguments):
            pass
    assert not Path(f"{scope_file}.used-{NONCE}").exists()


def test_nested_aids_pass_under_an_admitted_baseline(scope_file, monkeypatch):
    argv = ["-m", "chitragupta.review", "agenda", "a.md", "--basel", "b.json"]
    monkeypatch.setattr(sys, "orig_argv", ["python", *argv])
    _once(scope_file, argv)
    with guard.admit("review agenda", {"baseline": "b.json"}):
        for aid in ("review coverage", "review support", "review union"):
            with guard.admit(aid, {"write": True}):
                assert guard.files()
    with pytest.raises(WriteScopeRefused):
        with guard.admit("review coverage", {"write": True}):
            pass


def test_a_nested_write_under_a_run_that_files_nothing_is_refused(scope_file):
    scope_file.write_text("read\n", encoding="utf-8")
    with guard.admit("review agenda", {}):
        assert not guard.files()
        with pytest.raises(WriteScopeRefused):
            with guard.admit("review coverage", {"write": True}):
                pass


@pytest.mark.usefixtures("ledger_con")
def test_nested_aids_pass_through_the_real_recheck(isolated_config, monkeypatch, scope_file):
    from chitragupta.core.review import agenda

    draft = _aid_draft(isolated_config, monkeypatch)
    baseline = isolated_config.CONTENT_DIR / "baseline.agenda.json"
    baseline.write_text(json.dumps({"aid": "agenda", "items": []}), encoding="utf-8")
    argv = ["-m", "chitragupta.review", "agenda", str(draft), "--baseline", str(baseline)]
    monkeypatch.setattr(sys, "orig_argv", ["python", *argv])
    _once(scope_file, argv)
    payload = agenda.build_agenda_recheck(draft, baseline, formats=["md"])
    assert not [e for e in payload["refresh_errors"].values() if "WriteScopeRefused" in e]
    assert set(payload["written"]) == {"md", "json"}


def test_refuse_always_passes_only_unrestricted(scope_file, monkeypatch):
    with pytest.raises(WriteScopeRefused) as refused:
        guard.refuse_always("init")
    assert "`init`" in str(refused.value)
    with scope.override(UNRESTRICTED):
        guard.refuse_always("init")
    monkeypatch.delenv(scope.VARIABLE)
    guard.refuse_always("webapp")


def test_refuse_always_refuses_whatever_the_file_holds(scope_file, monkeypatch):
    argv = ["-m", "chitragupta.install", "full"]
    monkeypatch.setattr(sys, "orig_argv", ["python", *argv])
    _once(scope_file, argv, first="draft:content/drafts/a.md")
    with pytest.raises(WriteScopeRefused):
        guard.refuse_always("install")


def test_init_under_a_scope_writes_nothing(scope_file, tmp_path):
    from chitragupta.core.init import build_init

    target = tmp_path / "new-project"
    with pytest.raises(WriteScopeRefused):
        build_init(target)
    assert not target.exists()


def test_install_under_a_scope_starts_no_child(scope_file, monkeypatch):
    from chitragupta.core import install

    monkeypatch.setattr(install.subprocess, "run", pytest.fail)
    with pytest.raises(WriteScopeRefused):
        install.build_install("os-deps")
