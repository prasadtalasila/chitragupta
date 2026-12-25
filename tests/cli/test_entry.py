import errno
import io
import os
import signal
import subprocess
import sys

import pytest

from chitragupta.cli import entry, front
from chitragupta.cli import main as front_door
from chitragupta.core.config_load import ConfigError, NoProjectError
from chitragupta.core.corpus import ledger_refusals
from chitragupta.core.refusals import EnvironmentRefused, Refusal
from tests.conftest import REPO_ROOT


def _missing(*_args, **_kwargs):
    raise NoProjectError(entry.__file__, checkout=False)


def test_the_gate_code_is_the_ledgers_could_not_check_code():
    assert entry.EXIT_GATE_COULD_NOT_RUN == ledger_refusals.EXIT_UNREADABLE


@pytest.mark.parametrize(
    ("layer", "args", "code"),
    [
        ("draft", ["gate", "x.md"], 3),
        ("draft", ["gate"], 3),
        ("draft", ["spec", "gate"], 2),
        ("draft", [], 2),
        ("review", ["gate"], 2),
        ("corpus", ["ledger"], 2),
    ],
)
def test_only_the_gate_is_a_could_not_check(layer, args, code):
    assert entry.exit_code(layer, args) == code


def test_a_missing_project_is_one_line_on_stderr(capsys):
    assert entry.guarded("corpus", ["ledger"], _missing) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("No chitragupta project here")
    assert captured.err.count("\n") == 1


def test_a_result_passes_through():
    assert entry.guarded("corpus", [], lambda: 7) == 7


def test_any_other_error_is_not_swallowed():
    def boom():
        raise FileNotFoundError("other")

    with pytest.raises(FileNotFoundError, match="other"):
        entry.guarded("corpus", [], boom)


def test_a_shim_main_runs_the_named_attribute_with_its_arguments(monkeypatch):
    seen = {}

    def go(*args, **options):
        seen.update(args=args, options=options)
        return 5

    monkeypatch.setattr(entry.importlib, "import_module", lambda name: type("M", (), {"go": go}))
    assert entry.launcher("any.module", "corpus", "go")(["a"], flag=True) == 5
    assert seen == {"args": (["a"],), "options": {"flag": True}}


def test_a_shim_main_guards_the_import_itself(monkeypatch, capsys):
    monkeypatch.setattr(entry.importlib, "import_module", _missing)
    monkeypatch.setattr(entry.sys, "argv", ["python", "gate", "x.md"])
    assert entry.launcher("chitragupta.cli.draft", "draft")() == 3
    assert "No chitragupta project here" in capsys.readouterr().err


def test_a_shim_main_reads_the_gate_from_the_arguments_it_was_given(monkeypatch):
    monkeypatch.setattr(entry.importlib, "import_module", _missing)
    assert entry.launcher("chitragupta.cli.draft", "draft")(["gate", "x.md"]) == 3
    assert entry.launcher("chitragupta.cli.draft", "draft")(["spec"]) == 2


def test_the_front_door_guards_the_layer_import(monkeypatch, capsys):
    monkeypatch.setattr(front_door.importlib, "import_module", _missing)
    assert front_door.main(["corpus", "ledger"]) == 2
    assert "No chitragupta project here" in capsys.readouterr().err


def _raising(exc):
    def run(*_args, **_kwargs):
        raise exc

    return run


def test_a_setting_that_cannot_be_used_is_a_line_that_says_where_to_correct_it(capsys):
    assert entry.guarded("corpus", [], _raising(ConfigError("x must be a number"))) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("The settings cannot be used: x must be a number\nCorrect config.toml")
    assert entry.guarded("draft", ["gate"], _raising(ConfigError("x"))) == 3


def test_an_interrupt_is_a_line_and_130(capsys):
    assert entry.guarded("corpus", [], _raising(KeyboardInterrupt())) == 130
    assert capsys.readouterr().err == f"\n{entry.INTERRUPTED}\n"


def test_an_interrupt_while_the_package_loads_is_a_line(monkeypatch, capsys):
    monkeypatch.setattr(front_door, "main", _raising(KeyboardInterrupt()))
    assert front.main([]) == 130
    assert entry.INTERRUPTED in capsys.readouterr().err


@pytest.mark.parametrize(("args", "code"), [(["gate", "x.md"], 3), (["diff"], 1)])
def test_a_file_problem_is_a_line_and_the_gates_is_never_a_verdict(args, code, capsys):
    denied = PermissionError(errno.EACCES, "Permission denied", "x.md")
    assert entry.guarded("draft", args, _raising(denied)) == code
    assert entry.guarded("draft", args, _raising(EnvironmentRefused("told"))) == code
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("Permission denied: x.md.") and err.endswith("told\n")


@pytest.mark.parametrize("exc", [Refusal("a bug"), KeyError("a bug"), OSError("a bug")])
def test_what_nothing_names_keeps_its_traceback(exc):
    with pytest.raises(type(exc), match="a bug"):
        entry.guarded("draft", ["gate"], _raising(exc))


class _Closed(io.StringIO):
    def flush(self):
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")

    def fileno(self):
        return 99


def test_a_closed_pipe_is_a_line_and_stdout_goes_nowhere_after_it(monkeypatch, capsys):
    pointed = []
    monkeypatch.setattr(entry.os, "dup2", lambda _null, fd: pointed.append(fd))
    monkeypatch.setattr(sys, "stdout", _Closed())
    assert entry.guarded("corpus", [], lambda: 0) == 141
    assert pointed == [99]
    assert capsys.readouterr().err == f"{entry.PIPE_CLOSED}\n"


@pytest.mark.skipif(sys.platform == "win32", reason="no poll on Windows")
def test_a_pipes_missing_reader_is_seen_with_nothing_left_to_flush(monkeypatch):
    reader, writer = os.pipe()
    try:
        assert not entry._reader_gone(writer)
        os.close(reader)
        assert entry._reader_gone(writer)
        with monkeypatch.context() as patch:
            patch.delattr(entry.select, "poll")
            assert not entry._reader_gone(writer)
    finally:
        os.close(writer)


def test_another_programs_closed_pipe_keeps_its_traceback(monkeypatch):
    monkeypatch.setattr(entry, "_reader_gone", lambda _fd: False)
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(open(os.devnull, "wb")))
    with pytest.raises(BrokenPipeError):
        entry.guarded("corpus", [], _raising(BrokenPipeError(errno.EPIPE, "Broken pipe")))


SCRIPT = "from chitragupta.cli.entry import guarded; import sys, time; sys.exit(guarded('corpus', [], {}))"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals and pipes")
@pytest.mark.parametrize(
    ("body", "code", "told"),
    [
        ("lambda: (print('up', flush=True), time.sleep(60))", 130, entry.INTERRUPTED),
        ("lambda: (print('up', flush=True), input(), print('x' * 9))", 141, entry.PIPE_CLOSED),
    ],
)
def test_a_real_process_ends_on_its_line_alone(body, code, told):
    child = subprocess.Popen(
        [sys.executable, "-c", SCRIPT.format(body)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT)},
    )
    assert child.stdout.readline() == "up\n"
    child.stdout.close()
    if code == 130:
        child.send_signal(signal.SIGINT)
    else:
        child.stdin.write("\n")
        child.stdin.flush()
    assert child.stderr.read().strip() == told
    assert child.wait(timeout=30) == code
    child.stdin.close()
    child.stderr.close()
