import io
import sys

import pytest

import chitragupta.core.init as core_init
from chitragupta.cli import init
from chitragupta.core.refusals import Refusal
from tests.cli._purity import assert_renders_from_its_payload


@pytest.fixture
def source(init_source):
    return init_source


class TestMain:
    def test_default_directory_is_the_current_one(self, source, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        assert init.main([]) == 0
        assert (tmp_path / "config.toml").exists()

    def test_an_explicit_directory_is_honoured(self, source, tmp_path):
        dest = tmp_path / "elsewhere"
        assert init.main([str(dest)]) == 0
        assert (dest / "config.toml").exists()

    def test_dry_run_flag_reaches_scaffold(self, source, tmp_path):
        dest = tmp_path / "project"
        assert init.main([str(dest), "--dry-run"]) == 0
        assert not dest.exists()

    def test_force_flag_reaches_scaffold(self, source, tmp_path):
        dest = tmp_path / "project"
        init.main([str(dest)])
        (dest / "AGENTS.md").write_text("edited", encoding="utf-8")
        init.main([str(dest), "--force"])
        assert (dest / "AGENTS.md").read_text(encoding="utf-8") == "agent guidance"

    def test_help_exits_zero_and_is_short(self, capsys):
        with pytest.raises(SystemExit) as excinfo:
            init.main(["--help"])
        assert excinfo.value.code == 0
        out = capsys.readouterr().out
        assert "init" in out
        assert len(out.splitlines()) <= 20

    def test_help_does_not_print_the_module_docstring(self):
        assert init.DESCRIPTION != init.__doc__
        assert "\n\n" not in init.DESCRIPTION

    def test_stdout_is_the_report_one_line_each(self, source, tmp_path, capsys):
        dest = tmp_path / "project"
        assert init.main([str(dest), "--dry-run"]) == 0
        expected = core_init.scaffold(dest, dry_run=True)
        assert capsys.readouterr() == ("".join(f"{line}\n" for line in expected), "")

    def test_a_refusal_it_does_not_raise_itself_escapes(self, monkeypatch, tmp_path):
        def refused(*_args, **_kwargs):
            raise Refusal("not init's")

        monkeypatch.setattr(init, "build_init", refused)
        with pytest.raises(Refusal, match="not init's"):
            init.main([str(tmp_path)])


class TestAnIncompleteInstallationRefuses:
    def test_the_cli_exits_one_and_says_so(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(core_init, "SOURCE_ROOT", tmp_path / "nowhere")
        assert init.main([str(tmp_path / "project")]) == 1
        assert "[error]" in capsys.readouterr().err

    def test_the_whole_message_is_one_line_on_stderr(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(core_init, "SOURCE_ROOT", tmp_path / "nowhere")
        init.main([str(tmp_path / "project")])
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith("[error] this installation is missing .claude, ")
        assert err.endswith("Reinstall chitragupta-cli, or run from a git checkout.\n")
        assert err.count("\n") == 1


class TestADirectoryThatWouldShadowThePackageRefuses:
    def test_the_cli_exits_one_and_says_so(self, source, tmp_path, capsys):
        dest = tmp_path / "project"
        dest.mkdir()
        (dest / "chitragupta.py").write_text("", encoding="utf-8")
        assert init.main([str(dest)]) == 1
        assert "chitragupta.py" in capsys.readouterr().err

    def test_the_refusal_names_the_target_on_stderr_alone(self, source, tmp_path, capsys):
        dest = tmp_path / "project"
        (dest / "chitragupta").mkdir(parents=True)
        assert init.main([str(dest), "--dry-run"]) == 1
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith(f"[error] {dest} already contains chitragupta, ")


class TestNoAgentOption:
    def test_init_has_no_agent_option(self):
        with pytest.raises(SystemExit) as exc:
            init.build_parser().parse_args(["--agent", "codex"])
        assert exc.value.code == 2

    def test_every_harness_is_written(self, source, tmp_path):
        assert init.main([str(tmp_path)]) == 0
        assert (tmp_path / ".codex").is_dir()
        assert (tmp_path / ".agents").is_dir()
        assert (tmp_path / ".opencode").is_dir()


class Terminal(io.StringIO):
    def isatty(self):
        return True


class TestConfirm:
    def test_without_a_terminal_it_says_no_and_prints_nothing(self, monkeypatch, tmp_path, capsys):
        monkeypatch.setattr(sys, "stdin", io.StringIO("y\n"))
        assert init.confirm(tmp_path / "settings.json") is False
        assert capsys.readouterr() == ("", "")

    @pytest.mark.parametrize(
        ("answer", "said"),
        [("y\n", True), ("YES\n", True), ("n\n", False), ("\n", False), ("", False)],
    )
    def test_on_a_terminal_it_asks(self, monkeypatch, tmp_path, capsys, answer, said):
        monkeypatch.setattr(sys, "stdin", Terminal(answer))
        monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
        path = tmp_path / "settings.json"
        assert init.confirm(path) is said
        assert (
            capsys.readouterr().out
            == f"Add chitragupta's hooks and terminal policy to {path}? [y/N] "
        )

    def test_output_that_is_not_a_terminal_says_no(self, monkeypatch, tmp_path, capsys):
        monkeypatch.setattr(sys, "stdin", Terminal("y\n"))
        assert init.confirm(tmp_path / "settings.json") is False
        assert capsys.readouterr() == ("", "")

    def test_main_asks_about_an_existing_config(self, source, monkeypatch, tmp_path, capsys):
        settings = tmp_path / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text('{"permissions": {}}', encoding="utf-8")
        monkeypatch.setattr(sys, "stdin", Terminal("y\n"))
        monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
        assert init.main([str(tmp_path)]) == 0
        assert "chitragupta.terminal_hook" in settings.read_text(encoding="utf-8")
        assert f"added the hooks and terminal policy: {settings}" in capsys.readouterr().out


class TestRenderText:
    def test_it_renders_from_its_payload_alone(self, source, tmp_path, monkeypatch):
        payload = core_init.build_init(tmp_path / "p", dry_run=True)
        assert_renders_from_its_payload(init.render_text, payload, tmp_path, monkeypatch)

    def test_an_empty_report_prints_nothing(self):
        assert init.render_text({"report": []}) == ""
