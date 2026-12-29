import importlib.metadata

import pytest

import chitragupta.core.doctor as core_doctor
from chitragupta.cli import doctor
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.kits.install import codex_launcher, webapp_build_project

PAYLOAD = {
    "checks": [
        {"tag": "ok", "message": "pandoc found: /usr/bin/pandoc"},
        {"tag": "missing", "message": "pdf font Noto Serif: [x] installs it"},
    ]
}


class TestCheckOptionalPdflatex:
    def test_main_reports_it(self, monkeypatch, capsys):
        monkeypatch.setattr(core_doctor, "_check_optional_pdflatex", lambda: "[optional] marker")
        for name in (
            "_check_binaries",
            "_check_launchers",
            "_check_opencode_skills",
            "_check_pdf_fonts",
        ):
            monkeypatch.setattr(core_doctor, name, lambda *a: [])
        for name in (
            "_check_enrich_extra",
            "_check_gpu_torch",
            "_check_competing_distribution",
            "_check_webapp_build",
        ):
            monkeypatch.setattr(core_doctor, name, lambda: "[ok] x")
        assert doctor.main([]) == 0
        assert "[optional] marker" in capsys.readouterr().out


class TestCheckWebappBuild:
    project = staticmethod(webapp_build_project)

    def test_main_reports_it_and_still_exits_0(self, tmp_path, monkeypatch, capsys):
        self.project(tmp_path, monkeypatch, built=False)
        assert doctor.main([]) == 0
        assert "[missing] the webapp is not built" in capsys.readouterr().out


class TestMain:
    def test_exits_zero_regardless_of_findings(self, monkeypatch, capsys):
        monkeypatch.setattr(core_doctor.programs, "resolve_program", lambda b: None)
        monkeypatch.setattr(core_doctor.importlib.util, "find_spec", lambda name: None)
        monkeypatch.setattr(importlib.metadata, "distributions", lambda: [])
        assert doctor.main([]) == 0
        out = capsys.readouterr().out
        assert "[missing-binary]" in out

    def test_help_exits_zero(self):
        with pytest.raises(SystemExit) as excinfo:
            doctor.main(["--help"])
        assert excinfo.value.code == 0

    def test_help_does_not_print_the_module_docstring(self):
        assert doctor.DESCRIPTION != doctor.__doc__
        assert "\n\n" not in doctor.DESCRIPTION

    def test_stdout_is_the_text_of_the_payload_the_builder_returned(
        self, monkeypatch, capsys, tmp_path
    ):
        seen = []

        def built(root):
            seen.append(root)
            return PAYLOAD

        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(doctor, "build_doctor", built)
        assert doctor.main([]) == 0
        assert capsys.readouterr() == (doctor.render_text(PAYLOAD), "")
        assert len(seen) == 1 and seen[0].samefile(tmp_path)

    def test_an_unknown_flag_is_a_usage_error(self, capsys):
        with pytest.raises(SystemExit) as excinfo:
            doctor.main(["--bogus"])
        assert excinfo.value.code == 2
        assert "--bogus" in capsys.readouterr().err


class TestCheckLaunchers:
    codex = staticmethod(codex_launcher)

    def test_main_reports_it_and_still_exits_0(self, tmp_path, monkeypatch, capsys):
        self.codex(tmp_path, "no-such-interpreter-812")
        monkeypatch.chdir(tmp_path)
        assert doctor.main([]) == 0
        assert "[launcher] .codex/hooks.json" in capsys.readouterr().out


class TestRenderText:
    def test_each_check_is_its_tag_in_brackets_then_its_message(self):
        assert doctor.render_text(PAYLOAD) == (
            "[ok] pandoc found: /usr/bin/pandoc\n[missing] pdf font Noto Serif: [x] installs it\n"
        )

    def test_it_renders_from_its_payload_alone(self, tmp_path, monkeypatch):
        assert_renders_from_its_payload(doctor.render_text, PAYLOAD, tmp_path, monkeypatch)


class TestJson:
    def test_it_prints_the_document_its_text_renders_from(self, monkeypatch, capsys):
        monkeypatch.setattr(core_doctor.programs, "resolve_program", lambda b: None)
        monkeypatch.setattr(core_doctor.importlib.util, "find_spec", lambda name: None)
        monkeypatch.setattr(importlib.metadata, "distributions", lambda: [])
        document = assert_same_dict("doctor", [], capsys)
        assert list(document)[:3] == ["verb", "command", "version"]
        assert (document["verb"], document["command"]) == (
            "doctor",
            "python -m chitragupta.doctor --json",
        )
        assert [check["tag"] for check in document["checks"]].count("missing-binary") > 0
        assert doctor.main(["--json"]) == 0
