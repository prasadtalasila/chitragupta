import pytest

from chitragupta.cli import entry
from chitragupta.cli import main as front_door
from chitragupta.core.config_load import NoProjectError
from chitragupta.core.corpus import ledger_refusals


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
