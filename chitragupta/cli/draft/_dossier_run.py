"""Every `dossier` subcommand: build in the core, then print here."""

import argparse
import json
from types import ModuleType

from chitragupta.cli.draft import _dossier_lines, _dossier_reads, _dossier_writes

_GROUPS = (_dossier_reads, _dossier_writes)

BUILDS = {**_dossier_reads.BUILDS, **_dossier_writes.BUILDS}  # pylint: disable=invalid-name
RENDERS = {**_dossier_reads.RENDERS, **_dossier_writes.RENDERS}  # pylint: disable=invalid-name

# Each command catches only the refusals it raises itself.
CATCH = {command: tuple(table) for group in _GROUPS for command, table in group.REFUSALS.items()}


def _group(command: str) -> ModuleType:
    return next(group for group in _GROUPS if command in group.BUILDS)


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import notices, print_refusal, printed
    from chitragupta.core.verdicts import exit_code

    command, as_json = args.command, getattr(args, "json", False)
    group = _group(command)
    with notices(as_json=as_json):
        try:
            payload = group.ARGS[command](args)
        except CATCH[command] as exc:
            return print_refusal(exc, group.REFUSALS[command])
    if not as_json:
        _dossier_lines.write(group.LINES[command](payload))
    elif command == "versions":
        print(json.dumps(payload["versions"], indent=2))
    else:
        print(json.dumps(printed(payload, group.NOT_YET_PRINTED.get(command, ())), indent=2))
    # `dossier status --json` exits 0 whatever it found (docs/CLI.md):
    # draft-reviser reads a missing dossier from the document, not the code.
    if as_json and command == "status":
        return 0
    return exit_code(f"draft dossier {command}", payload)
