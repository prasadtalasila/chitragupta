import argparse
import json

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft._dossier_command import Command, joined
from chitragupta.cli.draft._dossier_run import COMMANDS
from chitragupta.core import results
from chitragupta.core.draft.dossier import _versions_commands


def test_every_subcommand_of_the_parser_has_a_record_and_no_other_does():
    actions = dossier_cli.build_parser()._actions
    (sub,) = [a for a in actions if isinstance(a, argparse._SubParsersAction)]
    assert set(sub.choices) == set(COMMANDS)
    assert dossier_cli.BUILDS.keys() == dossier_cli.RENDERS.keys() == COMMANDS.keys()


@pytest.mark.parametrize("name", sorted(COMMANDS))
def test_a_record_calls_the_builder_it_names(name):
    command = COMMANDS[name]
    built = {word for word in command.call.__code__.co_names if word.startswith("build_")}
    assert built == {command.build.__name__}
    assert command.call.__globals__[command.build.__name__] is command.build


def test_a_name_with_two_records_is_refused():
    record = COMMANDS["list"]
    with pytest.raises(RuntimeError, match="two records for one dossier command: list$"):
        joined({"list": record, "a": record}, {"b": record, "list": record})


def test_the_render_is_the_stdout_lines_alone():
    lines = [("stdout", "a\n"), ("stderr", "b\n"), ("stdout", "c\n")]
    record = Command(COMMANDS["list"].build, lambda _args: {}, lambda _payload: iter(lines), {})
    assert record.render({}) == "a\nc\n"


def test_a_snapshots_json_is_its_whole_payload_though_its_module_hides_a_key(
    dossier_draft, monkeypatch, capsys
):
    assert COMMANDS["snapshot"].hidden == _versions_commands.NOT_YET_PRINTED == ("draft_name",)
    built = []

    def kept(payload, hidden):
        built.append(payload)
        return printed(payload, hidden)

    printed = results.printed
    monkeypatch.setattr(results, "printed", kept)
    assert dossier_cli.main(["init", str(dossier_draft), "--genre", "survey"]) == 0
    capsys.readouterr()
    argv = ["snapshot", str(dossier_draft), "--label", "sent", "--json"]
    assert dossier_cli.main(argv) == 0
    assert capsys.readouterr().out == json.dumps(built[0], indent=2) + "\n"
