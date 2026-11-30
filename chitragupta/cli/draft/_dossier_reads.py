"""The split `dossier` reads: each builds in the core, then prints here."""

import argparse
import json
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from chitragupta.cli.draft import _dossier_lines
from chitragupta.cli.draft._dossier_evidence import (
    acronyms_suggest_lines,
    check_evidence_lines,
    render_acronyms_suggest,
    render_check_evidence,
)
from chitragupta.cli.draft._dossier_sections import (
    brief_lines,
    outline_lines,
    render_brief,
    render_outline,
    render_sections,
    sections_lines,
)
from chitragupta.cli.draft._dossier_status import dossier_status_lines, render_status
from chitragupta.cli.draft._dossier_versions import (
    render_snapshot,
    render_versions,
    snapshot_lines,
    versions_lines,
)
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._acronyms import build_dossier_acronyms_suggest
from chitragupta.core.draft.dossier._brief import build_dossier_brief
from chitragupta.core.draft.dossier._evidence_check import build_dossier_check_evidence
from chitragupta.core.draft.dossier._outline import build_dossier_outline
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.dossier._status import NOT_YET_PRINTED, build_dossier_status
from chitragupta.core.draft.dossier._versions import (
    VersionError,
    build_dossier_snapshot,
    build_dossier_versions,
)
from chitragupta.core.refusals import NotFound, Refusal, UsageRefused

BUILDS = {  # pylint: disable=invalid-name
    "status": build_dossier_status,
    "snapshot": build_dossier_snapshot,
    "versions": build_dossier_versions,
    "sections": build_dossier_sections,
    "outline": build_dossier_outline,
    "brief": build_dossier_brief,
    "acronyms-suggest": build_dossier_acronyms_suggest,
    "check-evidence": build_dossier_check_evidence,
}

RENDERS = {  # pylint: disable=invalid-name
    "status": render_status,
    "snapshot": render_snapshot,
    "versions": render_versions,
    "sections": render_sections,
    "outline": render_outline,
    "brief": render_brief,
    "acronyms-suggest": render_acronyms_suggest,
    "check-evidence": render_check_evidence,
}

_LINES: dict[str, Callable[[Any], Iterator[_dossier_lines.Line]]] = {
    "status": dossier_status_lines,
    "snapshot": snapshot_lines,
    "versions": versions_lines,
    "sections": sections_lines,
    "outline": outline_lines,
    "brief": brief_lines,
    "acronyms-suggest": acronyms_suggest_lines,
    "check-evidence": check_evidence_lines,
}

_ARGS: dict[str, Callable[[argparse.Namespace], Mapping[str, Any]]] = {
    "status": lambda a: build_dossier_status(a.draft, all_dossiers=a.all, as_json=a.json),
    "snapshot": lambda a: build_dossier_snapshot(a.draft, a.label),
    "versions": lambda a: build_dossier_versions(a.draft, as_json=a.json),
    "sections": lambda a: build_dossier_sections(a.draft, citekeys=a.citekeys, write=a.write),
    "outline": lambda a: build_dossier_outline(a.draft, check=a.check),
    "brief": lambda a: build_dossier_brief(a.draft, a.citekeys, section=a.section, check=a.check),
    "acronyms-suggest": lambda a: build_dossier_acronyms_suggest(a.draft, apply=a.apply),
    "check-evidence": lambda a: build_dossier_check_evidence(a.draft, score=a.score),
}

# `[error]` on stderr is how the dossier dispatcher printed these two
# before the split; each command's own refusals keep their stream.
_ERROR = ("[error] ", "stderr")
_BARE = ("", "stderr")
REFUSALS: dict[str, dict[type[Refusal], tuple[str, str]]] = {
    "status": {UsageRefused: _ERROR, DossierError: _ERROR},
    "snapshot": {NotFound: _ERROR, DossierError: _ERROR, VersionError: _ERROR},
    "versions": {DossierError: _ERROR, VersionError: _ERROR},
    "sections": {NotFound: _BARE, UsageRefused: _BARE, DossierError: _ERROR},
    "outline": {NotFound: _BARE, DossierError: _ERROR},
    "brief": {NotFound: _BARE, UsageRefused: _BARE, DossierError: _ERROR},
    "acronyms-suggest": {DossierError: _ERROR},
    "check-evidence": {NotFound: ("", "stdout"), DossierError: _ERROR},
}


# Each command catches only the refusals it raises itself.
CATCH = {command: tuple(table) for command, table in REFUSALS.items()}


def _printed(command: str, payload: Mapping[str, Any]) -> Any:
    if command == "versions":
        return payload["versions"]
    return {key: value for key, value in payload.items() if key not in NOT_YET_PRINTED}


def run_read(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import notices, print_refusal
    from chitragupta.core.verdicts import exit_code

    command, as_json = args.command, getattr(args, "json", False)
    with notices(as_json=as_json):
        try:
            payload = _ARGS[command](args)
        except CATCH[command] as exc:
            return print_refusal(exc, REFUSALS[command])
    if as_json:
        print(json.dumps(_printed(command, payload), indent=2))
        # `dossier status --json` exits 0 whatever it found (docs/CLI.md):
        # draft-reviser reads a missing dossier from the document, not the code.
        return 0
    _dossier_lines.write(_LINES[command](payload))
    return exit_code(f"draft dossier {command}", payload)
