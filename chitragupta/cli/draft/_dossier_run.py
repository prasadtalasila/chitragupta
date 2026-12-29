"""Every `dossier` subcommand: build in the core, then print here."""

import argparse
import json

from chitragupta.cli.draft import (
    _dossier_archive,
    _dossier_citekeys,
    _dossier_declare_author,
    _dossier_discover,
    _dossier_evidence,
    _dossier_lines,
    _dossier_outline_edits,
    _dossier_pick,
    _dossier_points,
    _dossier_scope,
    _dossier_sections,
    _dossier_skeleton,
    _dossier_stage,
    _dossier_status,
    _dossier_style,
    _dossier_upkeep,
    _dossier_versions,
)
from chitragupta.cli.draft._dossier_command import joined

COMMANDS = joined(
    _dossier_archive.COMMANDS,
    _dossier_citekeys.COMMANDS,
    _dossier_declare_author.COMMANDS,
    _dossier_discover.COMMANDS,
    _dossier_evidence.COMMANDS,
    _dossier_outline_edits.COMMANDS,
    _dossier_pick.COMMANDS,
    _dossier_points.COMMANDS,
    _dossier_scope.COMMANDS,
    _dossier_sections.COMMANDS,
    _dossier_skeleton.COMMANDS,
    _dossier_stage.COMMANDS,
    _dossier_status.COMMANDS,
    _dossier_style.COMMANDS,
    _dossier_upkeep.COMMANDS,
    _dossier_versions.COMMANDS,
)
BUILDS = {name: command.build for name, command in COMMANDS.items()}  # pylint: disable=invalid-name
RENDERS = {name: command.render for name, command in COMMANDS.items()}  # pylint: disable=invalid-name


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import dispatched, notices, print_dispatched, print_refusal
    from chitragupta.core.results import printed
    from chitragupta.core.refusals import Refusal, WriteScopeRefused
    from chitragupta.core.verdicts import exit_code

    command, as_json = COMMANDS[args.command], getattr(args, "json", False)
    with notices(as_json=as_json):
        try:
            payload = command.call(args)
        except (*command.refusals, WriteScopeRefused) as exc:
            return print_refusal(exc, command.refusals, as_json=as_json)
        except Refusal as exc:
            if not dispatched(exc, as_json, "draft"):
                raise
            return print_dispatched(exc)
    if as_json:
        print(json.dumps(printed(payload, command.hidden), indent=2))
    else:
        _dossier_lines.write(command.lines(payload))
    return exit_code(f"draft dossier {args.command}", payload)
