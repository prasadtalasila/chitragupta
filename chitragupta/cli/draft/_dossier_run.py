"""Every `dossier` subcommand: build in the core, then print here."""

import argparse
import json
from types import ModuleType

from chitragupta.cli.draft import (
    _dossier_lines,
    _dossier_outline_edits,
    _dossier_pick,
    _dossier_reads,
    _dossier_writes,
)

_GROUPS = (_dossier_reads, _dossier_writes, _dossier_pick, _dossier_outline_edits)

BUILDS = {name: build for group in _GROUPS for name, build in group.BUILDS.items()}  # pylint: disable=invalid-name
RENDERS = {name: render for group in _GROUPS for name, render in group.RENDERS.items()}  # pylint: disable=invalid-name

# Each command catches only the refusals it raises itself.
CATCH = {command: tuple(table) for group in _GROUPS for command, table in group.REFUSALS.items()}


def _group(command: str) -> ModuleType:
    return next(group for group in _GROUPS if command in group.BUILDS)


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import dispatched, notices, print_dispatched, print_refusal
    from chitragupta.core.results import printed
    from chitragupta.core.refusals import Refusal, WriteScopeRefused
    from chitragupta.core.verdicts import exit_code

    command, as_json = args.command, getattr(args, "json", False)
    group = _group(command)
    with notices(as_json=as_json):
        try:
            payload = group.ARGS[command](args)
        except (*CATCH[command], WriteScopeRefused) as exc:
            return print_refusal(exc, group.REFUSALS[command], as_json=as_json)
        except Refusal as exc:
            if not dispatched(exc, as_json, "draft"):
                raise
            return print_dispatched(exc)
    if as_json:
        print(json.dumps(printed(payload, group.NOT_YET_PRINTED.get(command, ())), indent=2))
    else:
        _dossier_lines.write(group.LINES[command](payload))
    return exit_code(f"draft dossier {command}", payload)
