import importlib.metadata
import json
import os
from types import SimpleNamespace

import pytest

import chitragupta.core.doctor as doctor
from tests.conftest import REPO_ROOT


class FakeEntryPoint(SimpleNamespace):
    group: str
    name: str


class FakeDistribution(SimpleNamespace):
    name: str
    entry_points: list


class TestCheckBinaries:
    def test_a_present_binary_is_ok(self, monkeypatch):
        monkeypatch.setattr(
            doctor.programs,
            "resolve_program",
            lambda b: "/usr/bin/pandoc" if b == "pandoc" else None,
        )
        lines = doctor._check_binaries()
        assert any(line.startswith("[ok] pandoc") for line in lines)

    def test_an_absent_binary_is_reported_missing(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: None)
        lines = doctor._check_binaries()
        assert all("[missing-binary]" in line for line in lines)
        assert len(lines) == len(doctor.BINARIES)

    def test_pdflatex_is_not_required_once_every_compile_is_lualatex(self):
        assert "pdflatex" not in doctor.BINARIES
        assert "lualatex" in doctor.BINARIES

    def test_the_tools_figure_look_needs_are_checked(self):
        assert {"pdftotext", "pdftoppm", "pdfinfo"} <= set(doctor.BINARIES)

    def test_the_book_builds_tools_are_checked(self):
        assert {"bibtexu", "upmendex"} <= set(doctor.BINARIES)

    def test_the_redlines_differ_is_checked(self):
        assert "latexdiff" in doctor.BINARIES


class TestCheckOptionalPdflatex:
    def test_an_absent_pdflatex_is_optional_not_missing(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: None)
        line = doctor._check_optional_pdflatex()
        assert line.startswith("[optional] pdflatex not found")
        assert "thesis template" in line
        assert "[missing-binary]" not in line

    def test_a_present_pdflatex_is_ok_and_said_to_be_optional(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
        line = doctor._check_optional_pdflatex()
        assert line.startswith("[ok] pdflatex found: /usr/bin/pdflatex")
        assert "optional" in line

    def test_main_reports_it(self, monkeypatch, capsys):
        monkeypatch.setattr(doctor, "_check_optional_pdflatex", lambda: "[optional] marker")
        for name in (
            "_check_binaries",
            "_check_launchers",
            "_check_opencode_skills",
            "_check_pdf_fonts",
        ):
            monkeypatch.setattr(doctor, name, lambda *a: [])
        for name in (
            "_check_enrich_extra",
            "_check_gpu_torch",
            "_check_competing_distribution",
            "_check_webapp_build",
        ):
            monkeypatch.setattr(doctor, name, lambda: "[ok] x")
        assert doctor.main([]) == 0
        assert "[optional] marker" in capsys.readouterr().out


class TestCheckPdfFonts:
    def test_no_font_loader_is_one_missing_binary_line(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: None)
        lines = doctor._check_pdf_fonts()
        assert len(lines) == 1
        assert lines[0].startswith("[missing-binary] luaotfload-tool")
        assert "texlive-luatex" in lines[0]

    def test_each_family_is_reported_found_or_missing(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
        present = {"STIX Two Text", "Noto Serif"}

        def fake_run(cmd, **kwargs):
            name = cmd[1].removeprefix("--find=")
            message = (
                f'luaotfload | resolve : Font "{name}" found!'
                if name in present
                else f'luaotfload | resolve : Cannot find "{name}" in index.'
            )
            return SimpleNamespace(returncode=0, stdout="", stderr=message)

        monkeypatch.setattr(doctor.pdf_fonts.subprocess, "run", fake_run)
        lines = doctor._check_pdf_fonts()
        assert len(lines) == len(doctor.pdf_fonts.all_families())
        assert "[ok] pdf font found: STIX Two Text" in lines
        assert "[ok] pdf font found: Noto Serif" in lines
        missing = [line for line in lines if line.startswith("[missing] pdf font")]
        assert len(missing) == len(lines) - 2
        assert all("chitragupta install os-deps" in line for line in missing)

    def test_a_missing_required_font_says_no_pdf_renders(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
        monkeypatch.setattr(doctor.pdf_fonts, "font_installed", lambda name: False)
        lines = dict(zip(doctor.pdf_fonts.all_families(), doctor._check_pdf_fonts()))
        assert "no pdf renders" in lines["STIX Two Text"]
        assert "a draft with a character only it has" in lines["Noto Serif"]

    def test_no_line_names_a_scripts_path(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: None)
        assert not any("scripts/" in line for line in doctor._check_pdf_fonts())


class TestCheckEnrichExtra:
    def test_importable_is_ok(self, monkeypatch):
        monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda name: object())
        assert "[ok]" in doctor._check_enrich_extra()

    def test_not_importable_names_the_command_that_fixes_it(self, monkeypatch):
        monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda name: None)
        result = doctor._check_enrich_extra()
        assert "[missing]" in result
        assert "chitragupta install enrich" in result
        assert "incomplete" not in result

    def test_a_partial_install_is_reported_and_names_what_is_missing(self, monkeypatch):
        monkeypatch.setattr(
            doctor.importlib.util,
            "find_spec",
            lambda name: object() if name == "sentence_transformers" else None,
        )
        result = doctor._check_enrich_extra()
        assert "[missing]" in result
        assert "incomplete" in result
        assert "docling" in result
        assert "sentence_transformers" not in result

    def test_every_module_the_extra_installs_is_probed(self):
        import re
        import tomllib

        data = tomllib.loads(REPO_ROOT.joinpath("pyproject.toml").read_text(encoding="utf-8"))
        requirements = data["project"]["optional-dependencies"]["enrich"]
        declared = [
            re.split(r"[<>=!~;\[ ]", requirement, maxsplit=1)[0] for requirement in requirements
        ]
        assert [name.replace("-", "_") for name in declared] == list(doctor.ENRICH_MODULES)


class TestCheckGpuTorch:
    def test_no_gpu_is_ok(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: None)
        assert "[ok] no GPU detected" in doctor._check_gpu_torch()

    def test_gpu_present_but_torch_missing_is_skipped(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: "/usr/bin/nvidia-smi")
        real_import = __import__

        def fake_import(name, *args, **kwargs):
            if name == "torch":
                raise ImportError("no torch")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr("builtins.__import__", fake_import)
        assert "[skipped]" in doctor._check_gpu_torch()

    def test_gpu_present_and_torch_sees_it_is_ok(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: "/usr/bin/nvidia-smi")
        fake_torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True))
        real_import = __import__

        def fake_import(name, *args, **kwargs):
            return fake_torch if name == "torch" else real_import(name, *args, **kwargs)

        monkeypatch.setattr("builtins.__import__", fake_import)
        assert "[ok] torch sees the GPU" in doctor._check_gpu_torch()

    def test_gpu_present_but_torch_cpu_only_names_the_fix(self, monkeypatch):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: "/usr/bin/nvidia-smi")
        fake_torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
        real_import = __import__

        def fake_import(name, *args, **kwargs):
            return fake_torch if name == "torch" else real_import(name, *args, **kwargs)

        monkeypatch.setattr("builtins.__import__", fake_import)
        result = doctor._check_gpu_torch()
        assert "[gpu-mismatch]" in result
        assert "chitragupta install gpu-torch" in result


class TestCompetingDistribution:
    def test_no_other_distribution_is_ok(self, monkeypatch):
        mine = FakeDistribution(
            name="chitragupta-cli",
            entry_points=[
                FakeEntryPoint(group="console_scripts", name="chitragupta"),
            ],
        )
        monkeypatch.setattr(importlib.metadata, "distributions", lambda: [mine])
        assert "[ok] no competing" in doctor._check_competing_distribution()

    def test_another_distribution_owning_chitragupta_is_a_collision(self, monkeypatch):
        mine = FakeDistribution(
            name="chitragupta-cli",
            entry_points=[
                FakeEntryPoint(group="console_scripts", name="chitragupta"),
            ],
        )
        theirs = FakeDistribution(
            name="chitragupta",
            entry_points=[
                FakeEntryPoint(group="console_scripts", name="chitragupta"),
            ],
        )
        monkeypatch.setattr(importlib.metadata, "distributions", lambda: [mine, theirs])
        result = doctor._check_competing_distribution()
        assert "[collision]" in result
        assert "chitragupta" in result

    def test_a_distribution_with_no_console_scripts_is_not_a_collision(self, monkeypatch):
        mine = FakeDistribution(name="chitragupta-cli", entry_points=[])
        unrelated = FakeDistribution(
            name="some-other-package",
            entry_points=[
                FakeEntryPoint(group="console_scripts", name="something-else"),
            ],
        )
        monkeypatch.setattr(importlib.metadata, "distributions", lambda: [mine, unrelated])
        assert "[ok] no competing" in doctor._check_competing_distribution()


class TestCheckWebappBuild:
    @staticmethod
    def project(root, monkeypatch, *, built=True, checkout=True):
        app, frontend = root / "app", root / "frontend"
        (frontend / "src").mkdir(parents=True)
        if checkout:
            (frontend / "package.json").write_text("{}", encoding="utf-8")
        app.mkdir()
        if built:
            (app / "index.html").write_text("<!doctype html>", encoding="utf-8")
        monkeypatch.setattr(doctor.webapp_build, "APP_DIR", app)
        monkeypatch.setattr(doctor.webapp_build, "FRONTEND_DIR", frontend)
        return app, frontend

    def test_a_fresh_build_is_ok(self, tmp_path, monkeypatch):
        app, frontend = self.project(tmp_path, monkeypatch)
        (frontend / "src" / "main.ts").write_text("x", encoding="utf-8")
        os.utime(frontend / "src" / "main.ts", (1, 1))
        assert doctor._check_webapp_build() == f"[ok] the webapp is built: {app}"

    def test_a_source_newer_than_the_build_is_stale_and_names_the_command(
        self, tmp_path, monkeypatch
    ):
        app, frontend = self.project(tmp_path, monkeypatch)
        os.utime(app / "index.html", (1, 1))
        (frontend / "src" / "main.ts").write_text("x", encoding="utf-8")
        line = doctor._check_webapp_build()
        assert line.startswith("[stale] ")
        assert "npm run build" in line
        assert str(frontend) in line

    def test_an_installed_package_is_never_stale(self, tmp_path, monkeypatch):
        app, _ = self.project(tmp_path, monkeypatch, checkout=False)
        os.utime(app / "index.html", (1, 1))
        assert doctor._check_webapp_build().startswith("[ok] ")

    @pytest.mark.parametrize("checkout, expected", [(True, "npm run build"), (False, "PyPI")])
    def test_a_missing_build_is_missing_in_both_forms(
        self, tmp_path, monkeypatch, checkout, expected
    ):
        self.project(tmp_path, monkeypatch, built=False, checkout=checkout)
        line = doctor._check_webapp_build()
        assert line.startswith("[missing] ")
        assert expected in line

    def test_main_reports_it_and_still_exits_0(self, tmp_path, monkeypatch, capsys):
        self.project(tmp_path, monkeypatch, built=False)
        assert doctor.main([]) == 0
        assert "[missing] the webapp is not built" in capsys.readouterr().out


class TestMain:
    def test_exits_zero_regardless_of_findings(self, monkeypatch, capsys):
        monkeypatch.setattr(doctor.programs, "resolve_program", lambda b: None)
        monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda name: None)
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


class TestCheckLaunchers:
    @staticmethod
    def codex(root, program):
        (root / ".codex").mkdir()
        hooks = {"PostToolUse": [{"hooks": [{"type": "command", "command": f"{program} x.py"}]}]}
        (root / ".codex" / "hooks.json").write_text(json.dumps({"hooks": hooks}), encoding="utf-8")

    def test_a_project_with_sound_launchers_is_ok(self, tmp_path):
        assert doctor._check_launchers(tmp_path) == ["[ok] every hook launcher found can start"]

    def test_a_dead_codex_launcher_is_named(self, tmp_path):
        self.codex(tmp_path, "no-such-interpreter-812")
        lines = doctor._check_launchers(tmp_path)
        assert len(lines) == 1
        assert lines[0].startswith("[launcher] .codex/hooks.json: ")
        assert "no-such-interpreter-812" in lines[0]

    def test_an_opencode_project_without_the_plugin_is_named(self, tmp_path):
        (tmp_path / ".opencode").mkdir()
        lines = doctor._check_launchers(tmp_path)
        assert "OpenCode runs no citation gate" in lines[0]

    def test_an_opencode_project_with_the_plugin_is_ok(self, tmp_path):
        (tmp_path / ".opencode" / "plugins").mkdir(parents=True)
        (tmp_path / ".opencode" / "plugins" / "chitragupta-gate.js").write_text("//")
        assert doctor._check_launchers(tmp_path)[0].startswith("[ok]")

    def test_main_reports_it_and_still_exits_0(self, tmp_path, monkeypatch, capsys):
        self.codex(tmp_path, "no-such-interpreter-812")
        monkeypatch.chdir(tmp_path)
        assert doctor.main([]) == 0
        assert "[launcher] .codex/hooks.json" in capsys.readouterr().out


class TestCheckOpencodeSkills:
    @staticmethod
    def project(root, rules):
        (root / ".opencode" / "skills" / "survey-writer-opencode").mkdir(parents=True)
        if rules is not None:
            config = {"permission": {"skill": rules}}
            (root / ".opencode" / "opencode.json").write_text(json.dumps(config), encoding="utf-8")

    def test_no_opencode_skills_says_nothing(self, tmp_path):
        assert doctor._check_opencode_skills(tmp_path) == []

    def test_a_complete_deny_list_is_ok(self, tmp_path):
        self.project(tmp_path, {"*": "allow", "survey-writer": "deny"})
        assert doctor._check_opencode_skills(tmp_path)[0].startswith("[ok]")

    @pytest.mark.parametrize("rules", [None, {"*": "allow"}, "deny", {"survey-writer": "ask"}])
    def test_a_missing_or_partial_deny_list_is_named(self, tmp_path, rules):
        self.project(tmp_path, rules)
        (line,) = doctor._check_opencode_skills(tmp_path)
        assert line.startswith("[skills]")
        assert "survey-writer" in line

    def test_a_config_that_is_not_json_is_named(self, tmp_path):
        self.project(tmp_path, None)
        (tmp_path / ".opencode" / "opencode.json").write_text("{not json", encoding="utf-8")
        assert doctor._check_opencode_skills(tmp_path)[0].startswith("[skills]")
