import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from chitragupta.core import tex_engine
from tests.conftest import lualatex_available

needs_lualatex = pytest.mark.skipif(not lualatex_available, reason="needs lualatex")


class TestWhatTheEngineIsTold:
    def test_reads_are_restricted_even_if_the_host_says_otherwise(self, monkeypatch):
        monkeypatch.setenv("openin_any", "a")
        assert tex_engine.engine_env()["openin_any"] == "r"

    def test_the_hosts_environment_still_reaches_the_engine(self, monkeypatch):
        monkeypatch.setenv("A_MARKER_ONLY_THE_HOST_SETS", "yes")
        assert tex_engine.engine_env()["A_MARKER_ONLY_THE_HOST_SETS"] == "yes"

    def test_extra_variables_are_merged_in(self):
        env = tex_engine.engine_env({"TEXINPUTS": "/d:"})
        assert env["TEXINPUTS"] == "/d:"
        assert env["openin_any"] == "r"

    def test_extra_variables_cannot_loosen_reads(self):
        assert tex_engine.engine_env({"openin_any": "a"})["openin_any"] == "r"

    def test_shell_escape_is_off_and_the_fence_is_loaded(self):
        opts = tex_engine.engine_opts()
        assert "-no-shell-escape" in opts
        fence = [o for o in opts if o.startswith("--lua=")]
        assert len(fence) == 1
        assert Path(fence[0].removeprefix("--lua=")).is_file()


_BEATS = (
    "import sys, time\n"
    "for _ in range(600):\n"
    "    with open(sys.argv[1], 'a') as beat:\n"
    "        beat.write('x')\n"
    "    time.sleep(0.05)\n"
)
_TREE = (
    "import subprocess, sys, time\n"
    f"subprocess.Popen([sys.executable, '-c', {_BEATS!r}, sys.argv[1]])\n"
    "time.sleep(30)\n"
)


def _beating(beat: Path) -> bool:
    before = beat.stat().st_size if beat.exists() else 0
    time.sleep(0.5)
    return (beat.stat().st_size if beat.exists() else 0) > before


def _wait_for_a_beat(beat: Path) -> None:
    deadline = time.monotonic() + 20
    while not beat.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert beat.exists()


class TestRun:
    def test_a_finished_run_returns_its_output_and_exit_code(self):
        code = "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"
        result = tex_engine.run(sys.executable, ["-c", code], timeout=30)
        assert (result.returncode, result.stdout.strip(), result.stderr.strip()) == (
            3,
            "out",
            "err",
        )

    def test_the_program_is_launched_by_absolute_path(self, monkeypatch):
        monkeypatch.setenv("PATH", str(Path(sys.executable).parent))
        result = tex_engine.run(Path(sys.executable).name, ["-c", "pass"], timeout=30)
        assert Path(result.args[0]).is_absolute()

    def test_a_program_that_is_not_on_path_is_not_launched(self):
        with pytest.raises(FileNotFoundError):
            tex_engine.run("no-such-program-for-chitragupta", [], timeout=30)

    def test_the_environment_and_directory_given_reach_the_child(self, tmp_path):
        code = "import os; print(os.environ['CG_MARK'], os.getcwd())"
        env = {**os.environ, "CG_MARK": "marked"}
        result = tex_engine.run(sys.executable, ["-c", code], timeout=30, cwd=tmp_path, env=env)
        assert result.stdout.split()[0] == "marked"
        assert Path(result.stdout.split()[1]).resolve() == tmp_path.resolve()

    def test_by_default_output_is_decoded_as_text_mode_always_has(self, monkeypatch):
        opened = []
        real = subprocess.Popen

        def popen(*args, **kwargs):
            opened.append(kwargs)
            return real(*args, **kwargs)

        monkeypatch.setattr(tex_engine.subprocess, "Popen", popen)
        tex_engine.run(sys.executable, ["-c", "pass"], timeout=30)
        assert (opened[0]["text"], opened[0]["encoding"], opened[0]["errors"]) == (True, None, None)

    def test_an_encoding_and_an_error_handler_can_be_named(self):
        code = "import sys; sys.stdout.buffer.write(b'caf\\xc3\\xa9 \\xff')"
        result = tex_engine.run(
            sys.executable, ["-c", code], timeout=30, encoding="utf-8", errors="replace"
        )
        assert result.stdout == "caf\u00e9 \ufffd"

    def test_a_run_past_its_limit_ends_the_whole_process_tree(self, tmp_path, monkeypatch):
        monkeypatch.setattr(tex_engine, "_KILL_TIMEOUT", 2)
        beat = tmp_path / "beat"
        with pytest.raises(subprocess.TimeoutExpired):
            tex_engine.run(sys.executable, ["-c", _TREE, str(beat)], timeout=8)
        assert beat.exists()
        assert not _beating(beat)

    def test_an_interrupt_leaves_no_child_behind(self, tmp_path, monkeypatch):
        monkeypatch.setattr(tex_engine, "_KILL_TIMEOUT", 2)
        beat = tmp_path / "beat"
        real = subprocess.Popen.communicate
        calls = []

        def interrupted(self, *args, **kwargs):
            calls.append(1)
            if len(calls) == 1:
                _wait_for_a_beat(beat)
                raise KeyboardInterrupt
            return real(self, *args, **kwargs)

        monkeypatch.setattr(subprocess.Popen, "communicate", interrupted)
        with pytest.raises(KeyboardInterrupt):
            tex_engine.run(sys.executable, ["-c", _TREE, str(beat)], timeout=30)
        assert not _beating(beat)

    @pytest.mark.skipif(sys.platform == "win32", reason="os.kill ends the process on Windows")
    def test_sigterm_ends_the_tree_before_this_process_stops(self, tmp_path, monkeypatch):
        if threading.current_thread() is not threading.main_thread():
            pytest.skip("signals reach the main thread only")
        monkeypatch.setattr(tex_engine, "_KILL_TIMEOUT", 2)
        beat = tmp_path / "beat"

        def terminate():
            _wait_for_a_beat(beat)
            os.kill(os.getpid(), signal.SIGTERM)

        before = signal.getsignal(signal.SIGTERM)
        sender = threading.Thread(target=terminate)
        sender.start()
        try:
            with pytest.raises(KeyboardInterrupt):
                tex_engine.run(sys.executable, ["-c", _TREE, str(beat)], timeout=30)
        finally:
            sender.join()
        assert not _beating(beat)
        assert signal.getsignal(signal.SIGTERM) is before

    def test_off_the_main_thread_no_signal_handler_is_installed(self):
        seen = []

        def call():
            code = "print('out')"
            seen.append(tex_engine.run(sys.executable, ["-c", code], timeout=30).stdout.strip())

        worker = threading.Thread(target=call)
        worker.start()
        worker.join()
        assert seen == ["out"]

    def test_windows_ends_the_tree_with_taskkill_found_on_path(self, monkeypatch):
        child, ran = _Child(), []
        monkeypatch.setattr(tex_engine.programs, "require_program", lambda name: f"/abs/{name}")
        monkeypatch.setattr(
            tex_engine.subprocess, "run", lambda argv, **kwargs: ran.append((argv, kwargs))
        )
        tex_engine._end_tree(child, platform="win32")
        assert ran[0][0] == ["/abs/taskkill", "/PID", "4242", "/T", "/F"]
        assert ran[0][1]["timeout"] == tex_engine._KILL_TIMEOUT
        assert child.calls == ["kill", "communicate"]

    def test_windows_still_ends_the_child_when_taskkill_cannot_run(self, monkeypatch):
        child = _Child()

        def missing(name):
            raise FileNotFoundError(name)

        monkeypatch.setattr(tex_engine.programs, "require_program", missing)
        tex_engine._end_tree(child, platform="win32")
        assert child.calls == ["kill", "communicate"]

    def test_a_lookup_that_fails_some_other_way_still_ends_the_child(self, monkeypatch):
        child = _Child()

        def broken(name):
            raise RuntimeError(name)

        monkeypatch.setattr(tex_engine.programs, "require_program", broken)
        with pytest.raises(RuntimeError):
            tex_engine._end_tree(child, platform="win32")
        assert child.calls == ["kill", "communicate"]

    def test_a_failure_while_ending_the_tree_does_not_replace_the_callers_exception(
        self, monkeypatch
    ):
        def interrupted(self, *args, **kwargs):
            raise KeyboardInterrupt

        def broken(process):
            process.kill()
            raise RuntimeError("the kill failed")

        monkeypatch.setattr(subprocess.Popen, "communicate", interrupted)
        monkeypatch.setattr(tex_engine, "_end_tree", broken)
        with pytest.raises(KeyboardInterrupt):
            tex_engine.run(sys.executable, ["-c", "import time; time.sleep(20)"], timeout=30)

    def test_stop_running_ends_a_tree_waited_on_by_another_thread(self, tmp_path, monkeypatch):
        monkeypatch.setattr(tex_engine, "_KILL_TIMEOUT", 2)
        beat, results = tmp_path / "beat", []

        def call():
            results.append(tex_engine.run(sys.executable, ["-c", _TREE, str(beat)], timeout=60))

        worker = threading.Thread(target=call)
        worker.start()
        _wait_for_a_beat(beat)
        started = time.monotonic()
        tex_engine.stop_running()
        worker.join(timeout=15)
        assert not worker.is_alive()
        assert time.monotonic() - started < 15
        assert results[0].returncode != 0
        assert not _beating(beat)
        assert not tex_engine._RUNNING

    def test_stop_running_with_nothing_running_returns(self):
        tex_engine.stop_running()
        assert not tex_engine._RUNNING

    def test_a_finished_run_leaves_nothing_to_stop(self):
        tex_engine.run(sys.executable, ["-c", "pass"], timeout=30)
        assert not tex_engine._RUNNING

    def test_stop_running_ends_every_child_though_one_kill_fails(self, monkeypatch):
        first, second = _Child(), _Child()
        first.kill = lambda: (_ for _ in ()).throw(OSError("gone"))
        monkeypatch.setattr(tex_engine, "_RUNNING", {first, second})
        monkeypatch.setattr(tex_engine.os, "killpg", lambda pid, sig: None, raising=False)
        monkeypatch.setattr(tex_engine.programs, "require_program", lambda name: f"/abs/{name}")
        monkeypatch.setattr(tex_engine.subprocess, "run", lambda argv, **kwargs: None)
        tex_engine.stop_running()
        assert second.calls == ["kill"]

    @pytest.mark.parametrize("stop", ["limit", "interrupt"])
    def test_on_windows_without_taskkill_the_child_ends_and_the_callers_exception_is_kept(
        self, monkeypatch, stop
    ):
        real_require, real_end, real_communicate = (
            tex_engine.programs.require_program,
            tex_engine._end_tree,
            subprocess.Popen.communicate,
        )
        children = []

        def require(name):
            if name == "taskkill":
                raise FileNotFoundError(name)
            return real_require(name)

        def communicate(self, *args, **kwargs):
            children.append(self)
            if stop == "interrupt" and len(children) == 1:
                raise KeyboardInterrupt
            return real_communicate(self, *args, **kwargs)

        monkeypatch.setattr(tex_engine.programs, "require_program", require)
        monkeypatch.setattr(
            tex_engine, "_end_tree", lambda process: real_end(process, platform="win32")
        )
        monkeypatch.setattr(subprocess.Popen, "communicate", communicate)
        expected = subprocess.TimeoutExpired if stop == "limit" else KeyboardInterrupt
        with pytest.raises(expected):
            tex_engine.run(sys.executable, ["-c", "import time; time.sleep(60)"], timeout=1)
        assert children[0].poll() is not None

    def test_a_tree_that_will_not_end_does_not_hold_the_caller(self, monkeypatch):
        child = _Child(hangs=True)
        monkeypatch.setattr(tex_engine.programs, "require_program", lambda name: f"/abs/{name}")
        monkeypatch.setattr(tex_engine.subprocess, "run", lambda argv, **kwargs: None)
        tex_engine._end_tree(child, platform="win32")
        assert child.calls == ["kill", "communicate"]


class _Child:
    pid = 4242

    def __init__(self, hangs=False):
        self.calls, self._hangs = [], hangs

    def kill(self):
        self.calls.append("kill")

    def communicate(self, timeout):
        self.calls.append("communicate")
        if self._hangs:
            raise subprocess.TimeoutExpired("child", timeout)


def _compile(directory: Path, body: str) -> tuple[subprocess.CompletedProcess, str]:
    main = directory / "doc.tex"
    main.write_text(
        "\\documentclass{article}\\usepackage{fontspec}\\usepackage{tikz}\n"
        f"\\begin{{document}}\n{body}\n\\end{{document}}\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            shutil.which("lualatex"),
            *tex_engine.engine_opts(),
            "-interaction=nonstopmode",
            str(main),
        ],
        cwd=directory,
        env=tex_engine.engine_env({"TEXINPUTS": f"{directory}{os.pathsep}"}),
        capture_output=True,
        text=True,
        check=False,
    )
    log = (directory / "doc.log").read_text(encoding="utf-8", errors="replace")
    return result, log


def _kpse_value(name: str) -> str:
    found = subprocess.run(
        [shutil.which("kpsewhich"), f"-var-value={name}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return found.stdout.strip()


@pytest.mark.slow
@needs_lualatex
class TestARealEngine:
    def test_a_document_with_the_render_s_fonts_compiles(self, tmp_path):
        result, _ = _compile(tmp_path, "x \u2264 y")
        assert result.returncode == 0, result.stdout[-1500:]

    def test_a_figure_under_the_draft_still_loads(self, tmp_path):
        (tmp_path / "figures").mkdir()
        (tmp_path / "figures" / "x.tex").write_text("\\node (a) {FIGOK};\n", encoding="utf-8")
        result, _ = _compile(
            tmp_path,
            "\\begin{tikzpicture}\\input{figures/x}\\end{tikzpicture}\n"
            "\\begin{tikzpicture}\\input{./figures/x.tex}\\end{tikzpicture}",
        )
        assert result.returncode == 0, result.stdout[-1500:]

    def test_an_absolute_name_inside_the_compile_directory_loads(self, tmp_path):
        (tmp_path / "x.tex").write_text("INSIDEOK\n", encoding="utf-8")
        result, _ = _compile(tmp_path, f"\\input{{{tmp_path / 'x.tex'}}}")
        assert result.returncode == 0, result.stdout[-1500:]

    def test_climbing_out_of_the_compile_directory_is_refused(self, tmp_path):
        (tmp_path / "secret.txt").write_text("TOPSECRETWORD\n", encoding="utf-8")
        draft = tmp_path / "draft"
        draft.mkdir()
        _, log = _compile(draft, f"\\input{{{draft}/../secret.txt}}")
        assert "chitragupta: refused TeX read of" in log
        assert "TOPSECRETWORD" not in log

    @pytest.mark.parametrize(
        "body",
        [
            "\\input{../secret.txt}",
            "\\input{SECRETABS}",
            "\\openin1=SECRETABS \\read1 to\\got \\typeout{GOT:\\got}",
        ],
    )
    def test_a_read_outside_the_draft_is_refused_and_logged(self, tmp_path, body):
        secret = tmp_path / "secret.txt"
        secret.write_text("TOPSECRETWORD\n", encoding="utf-8")
        draft = tmp_path / "draft"
        draft.mkdir()
        _, log = _compile(draft, body.replace("SECRETABS", str(secret)))
        assert "chitragupta: refused TeX read of" in log
        assert "TOPSECRETWORD" not in log

    @pytest.mark.parametrize(
        "body",
        [
            "\\input{$CG_OUTSIDE/secret.txt}",
            "\\input{${CG_OUTSIDE}/secret.txt}",
            "\\input{\\string~/secret.txt}",
            "\\openin1=$CG_OUTSIDE/secret.txt \\read1 to\\got \\typeout{GOT:\\got}",
            "\\openin1=\\string~/secret.txt \\read1 to\\got \\typeout{GOT:\\got}",
            "\\openin1=!!\\string~/secret.txt \\read1 to\\got \\typeout{GOT:\\got}",
        ],
    )
    def test_a_name_kpathsea_would_expand_is_refused_and_logged(self, tmp_path, monkeypatch, body):
        secret = tmp_path / "secret.txt"
        secret.write_text("TOPSECRETWORD\n", encoding="utf-8")
        for name in ("TEXMFVAR", "TEXMFCONFIG", "TEXMFHOME"):
            monkeypatch.setenv(name, _kpse_value(name))
        monkeypatch.setenv("CG_OUTSIDE", str(tmp_path))
        monkeypatch.setenv("HOME", str(tmp_path))
        draft = tmp_path / "draft"
        draft.mkdir()
        _, log = _compile(draft, body)
        assert "chitragupta: refused TeX read of" in log
        assert "TOPSECRETWORD" not in log
        assert str(secret) not in log

    def test_a_file_named_with_braces_under_the_draft_still_loads(self, tmp_path):
        (tmp_path / "{a,b}.tex").write_text("BRACESOK\n", encoding="utf-8")
        result, log = _compile(tmp_path, "\\input{\\string{a,b\\string}.tex}")
        assert result.returncode == 0, result.stdout[-1500:]
        assert "chitragupta: refused TeX read of" not in log


def test_input_reaches_the_program():
    done = tex_engine.run(
        sys.executable,
        ["-c", "import sys; print(sys.stdin.read().upper())"],
        timeout=60,
        input="ok",
    )
    assert done.stdout.strip() == "OK"
