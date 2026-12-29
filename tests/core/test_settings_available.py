import importlib.util

import pytest

from chitragupta.core import settings
from chitragupta.core.settings import available, checks, doctor_report, file
from tests.conftest import run_python

ALL_MISSING = frozenset({"docling", "enrich"})


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch):
    for setting in settings.SETTINGS:
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return tmp_path


def only_missing(monkeypatch, *names):
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda m: None if m in names else real(m))


def test_missing_names_what_cannot_be_imported(monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda module: object())
    assert available.missing() == frozenset()
    only_missing(monkeypatch, "docling")
    assert available.missing() == ALL_MISSING
    monkeypatch.undo()
    only_missing(monkeypatch, "chromadb")
    assert "enrich" in available.missing() and "docling" not in available.missing()


@pytest.mark.parametrize(
    "name,need",
    [
        ("parser.ocr", "docling"),
        ("parser.formulas", "docling"),
        ("parser.start_method", "docling"),
        ("enrich.rerank", "enrich"),
        ("discover.min_similarity", "enrich"),
        ("parser.document_timeout", None),
        ("bib.path", None),
    ],
)
def test_each_setting_names_what_it_needs(name, need):
    assert available.needs(settings.by_name(name)) == need


def test_docling_is_not_offered_without_it():
    backend = settings.by_name("parser.backend")
    assert available.choices(backend, frozenset()) == ("pdftotext", "docling")
    assert available.choices(backend, ALL_MISSING) == ("pdftotext",)


@pytest.mark.parametrize(
    "name,text", [("parser.backend", "docling"), ("parser.ocr", "true"), ("enrich.rerank", "true")]
)
def test_changing_to_what_is_not_installed_is_an_error(project, monkeypatch, name, text):
    monkeypatch.setattr(available, "missing", lambda: ALL_MISSING)
    errors = checks.review(project, file.read(project), {name: text}).errors
    assert "not installed" in errors[name]


def test_a_value_the_file_already_holds_does_not_block_a_save(project, monkeypatch):
    monkeypatch.setattr(available, "missing", lambda: ALL_MISSING)
    (project / "config.toml").write_text('[parser]\nbackend = "docling"\n', encoding="utf-8")
    found = checks.review(project, file.read(project), {"bib.path": "a.bib"})
    assert found.errors == {} and found.found["parser.backend"] == "docling"


def test_the_doctor_report_is_doctors_own_checks(project):
    found = doctor_report.run(project)
    assert {"tag", "message"} <= set(found[0]) and any(c["tag"] == "ok" for c in found)


def test_a_doctor_that_cannot_run_is_reported_not_raised(project, monkeypatch):
    monkeypatch.setattr(doctor_report, "COMMAND", ("-c", "raise SystemExit('boom')"))
    assert doctor_report.run(project) == [{"tag": "error", "message": "boom"}]


def test_the_report_loads_no_configuration_in_this_process():
    script = (
        "import sys\n"
        "from chitragupta.core.settings import available, doctor_report\n"
        "available.missing()\n"
        "print('chitragupta.core.config' in sys.modules)"
    )
    assert run_python("-c", script, check=True).stdout.strip() == "False"
