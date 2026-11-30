import ast
from pathlib import Path

import pytest

import chitragupta.cli
from chitragupta.cli import _run
from chitragupta.cli.corpus import discover
from chitragupta.cli.draft import _dossier_reads, _dossier_writes
from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import verdicts
from tests.cli._census import leaves

CLI = Path(chitragupta.cli.__file__).parent


def seven(_payload):
    return 7


def _mentions_json(node):
    return any(
        (isinstance(n, ast.Name) and "json" in n.id)
        or (isinstance(n, ast.Attribute) and "json" in n.attr)
        for n in ast.walk(node)
    )


def mode_dependent_returns(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and _mentions_json(node.test):
            branches = ast.Module(body=[*node.body, *node.orelse], type_ignores=[])
            found += [n.lineno for n in ast.walk(branches) if isinstance(n, ast.Return)]
    return found


def test_no_cli_module_picks_its_exit_code_by_the_json_flag():
    found = {}
    for path in sorted(CLI.rglob("*.py")):
        lines = mode_dependent_returns(ast.parse(path.read_text(encoding="utf-8")))
        if lines:
            found[path.relative_to(CLI).as_posix()] = lines
    assert found == {}


def test_the_scan_finds_a_return_chosen_by_the_json_flag():
    tree = ast.parse(
        "def run(args, payload):\n"
        "    if args.json and payload:\n"
        "        return 0\n"
        "    return exit_code(payload)\n"
    )
    assert mode_dependent_returns(tree) == [3]


def test_every_verdict_row_is_a_leaf():
    assert set(verdicts.VERDICTS) <= set(leaves())


def test_the_shared_runner_exits_with_the_verdict_in_both_modes(monkeypatch, capsys):
    monkeypatch.setitem(verdicts.VERDICTS, "x run", f"{__name__}:seven")
    codes = [_run.run("x run", lambda: {}, lambda _: "", as_json=mode) for mode in (False, True)]
    assert codes == [7, 7]


@pytest.mark.parametrize(
    "group, command",
    [(_dossier_reads, "status"), (_dossier_reads, "versions"), (_dossier_writes, "apply-renames")],
)
def test_a_dossier_command_exits_with_its_verdict_in_both_modes(
    group, command, monkeypatch, capsys
):
    monkeypatch.setitem(group.ARGS, command, lambda _args: {"view": "no_dossier"})
    monkeypatch.setitem(group.LINES, command, lambda _payload: iter(()))
    monkeypatch.setitem(verdicts.VERDICTS, f"draft dossier {command}", f"{__name__}:seven")
    codes = [dossier_cli.main([command, "d.md", *mode]) for mode in ([], ["--json"])]
    assert codes == [7, 7]


def test_discover_exits_with_its_verdict_in_both_modes(monkeypatch, capsys):
    monkeypatch.setattr(discover, "_build", lambda _args: {"view": "written", "written": "x"})
    monkeypatch.setitem(verdicts.VERDICTS, "corpus discover", f"{__name__}:seven")
    assert [discover.main(mode) for mode in ([], ["--json"])] == [7, 7]
