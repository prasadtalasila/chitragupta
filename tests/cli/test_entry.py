import os

import pytest

from chitragupta.cli import entry
from chitragupta.cli import main as front_door
from chitragupta.core.config_load import ConfigValueError, NoProjectError
from chitragupta.core.corpus import ledger_refusals
from tests.conftest import run_python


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


def _bad_value(*_args, **_kwargs):
    raise ConfigValueError("[retrieval].k1 must be a finite number at least 0, not -1.0.")


def test_a_refused_config_value_is_its_one_line_and_exit_1(capsys):
    assert entry.guarded("corpus", ["ledger"], _bad_value) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "[retrieval].k1 must be a finite number at least 0, not -1.0.\n"


def test_a_refused_config_value_in_the_gate_keeps_exit_1(capsys):
    assert entry.guarded("draft", ["gate", "x.md"], _bad_value) == 1
    assert capsys.readouterr().err.count("\n") == 1


def test_the_front_door_and_a_shim_print_a_refused_value_alone(monkeypatch, capsys):
    monkeypatch.setattr(front_door.importlib, "import_module", _bad_value)
    assert front_door.main(["corpus", "ledger"]) == 1
    monkeypatch.setattr(entry.importlib, "import_module", _bad_value)
    assert entry.launcher("chitragupta.cli.review", "review")(["agenda", "x"]) == 1
    assert capsys.readouterr().err.count("\n") == 2


def test_another_value_error_is_not_swallowed():
    def boom():
        raise ValueError("a bug")

    with pytest.raises(ValueError, match="a bug"):
        entry.guarded("corpus", [], boom)


BAD_CONFIGS = [
    ("", {"RETRIEVAL_K1": "nan"}, ["doctor"], "RETRIEVAL_K1 in the environment sets"),
    ("[retrieval]\nk1 = -1\n", {}, ["review", "--help"], "[retrieval].k1 must be"),
    ("[retrieval\nk1 = 2\n", {}, ["draft", "gate", "x.md"], "is not valid TOML: "),
    ('[author]\nid = "A B"\n', {}, ["webapp", "--no-browser"], "author/id (or AUTHOR_ID)"),
]


@pytest.mark.parametrize(
    ("toml", "env", "argv", "said"), BAD_CONFIGS, ids=[" ".join(c[2]) for c in BAD_CONFIGS]
)
def test_a_bad_config_value_is_one_line_with_no_traceback(tmp_path, toml, env, argv, said):
    (tmp_path / "config.toml").write_text(toml, encoding="utf-8")
    kept = {k: v for k, v in os.environ.items() if k not in ("CONFIG_PATH", "RETRIEVAL_K1")}
    child = {**kept, "CHITRAGUPTA_PROJECT": str(tmp_path), **env}
    result = run_python("-m", "chitragupta", *argv, cwd=tmp_path, env=child, timeout=60)
    assert result.returncode == 1, result.stderr
    assert result.stdout == ""
    assert "Traceback" not in result.stderr
    assert result.stderr.count("\n") == 1
    assert said in result.stderr
