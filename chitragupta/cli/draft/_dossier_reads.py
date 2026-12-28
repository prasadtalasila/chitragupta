"""The split `dossier` reads: each builds in the core; `_dossier_run` prints it."""

import argparse
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from chitragupta.cli.draft import _dossier_lines
from chitragupta.cli.draft._dossier_archive import backups_lines, render_backups
from chitragupta.cli.draft._dossier_discover import discover_lines, render_discover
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
from chitragupta.cli.draft._dossier_upkeep import render_upkeep, upkeep_lines
from chitragupta.cli.draft._dossier_versions import (
    render_snapshot,
    render_versions,
    snapshot_lines,
    versions_lines,
)
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._acronyms import build_dossier_acronyms_suggest
from chitragupta.core.draft.dossier._backups import build_dossier_backups
from chitragupta.core.draft.dossier._brief import build_dossier_brief
from chitragupta.core.draft.dossier._discover import build_dossier_discover
from chitragupta.core.draft.dossier._evidence_check import build_dossier_check_evidence
from chitragupta.core.draft.dossier._outline import build_dossier_outline
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.dossier._status import NOT_YET_PRINTED as STATUS_NOT_YET_PRINTED
from chitragupta.core.draft.dossier._status import build_dossier_status
from chitragupta.core.draft.dossier._upkeep import build_dossier_upkeep
from chitragupta.core.draft.dossier._versions import VersionError
from chitragupta.core.draft.dossier._versions_commands import (
    NOT_YET_PRINTED as VERSIONS_NOT_YET_PRINTED,
    build_dossier_snapshot,
    build_dossier_versions,
)
from chitragupta.core.refusals import NotFound, Refusal, UsageRefused

BUILDS = {  # pylint: disable=invalid-name
    "status": build_dossier_status,
    "snapshot": build_dossier_snapshot,
    "versions": build_dossier_versions,
    "backups": build_dossier_backups,
    "sections": build_dossier_sections,
    "outline": build_dossier_outline,
    "brief": build_dossier_brief,
    "acronyms-suggest": build_dossier_acronyms_suggest,
    "check-evidence": build_dossier_check_evidence,
    "upkeep": build_dossier_upkeep,
    "discover": build_dossier_discover,
}

RENDERS = {  # pylint: disable=invalid-name
    "status": render_status,
    "snapshot": render_snapshot,
    "versions": render_versions,
    "backups": render_backups,
    "sections": render_sections,
    "outline": render_outline,
    "brief": render_brief,
    "acronyms-suggest": render_acronyms_suggest,
    "check-evidence": render_check_evidence,
    "upkeep": render_upkeep,
    "discover": render_discover,
}

LINES: dict[str, Callable[[Any], Iterator[_dossier_lines.Line]]] = {
    "status": dossier_status_lines,
    "snapshot": snapshot_lines,
    "versions": versions_lines,
    "backups": backups_lines,
    "sections": sections_lines,
    "outline": outline_lines,
    "brief": brief_lines,
    "acronyms-suggest": acronyms_suggest_lines,
    "check-evidence": check_evidence_lines,
    "upkeep": upkeep_lines,
    "discover": discover_lines,
}

ARGS: dict[str, Callable[[argparse.Namespace], Mapping[str, Any]]] = {
    "status": lambda a: build_dossier_status(
        a.draft, all_dossiers=a.all, steps=a.steps, as_json=a.json
    ),
    "snapshot": lambda a: build_dossier_snapshot(a.draft, a.label, new_revision=a.new_revision),
    "versions": lambda a: build_dossier_versions(a.draft, as_json=a.json),
    "backups": lambda a: build_dossier_backups(a.draft),
    "sections": lambda a: build_dossier_sections(a.draft, citekeys=a.citekeys, write=a.write),
    "outline": lambda a: build_dossier_outline(a.draft, check=a.check),
    "brief": lambda a: build_dossier_brief(a.draft, a.citekeys, section=a.section, check=a.check),
    "acronyms-suggest": lambda a: build_dossier_acronyms_suggest(a.draft, apply=a.apply),
    "check-evidence": lambda a: build_dossier_check_evidence(a.draft, score=a.score),
    "upkeep": lambda a: build_dossier_upkeep(a.draft, job=a.job),
    "discover": lambda a: build_dossier_discover(
        a.query,
        paper=a.paper,
        title=a.title,
        draft=a.draft,
        contested=a.contested,
        topic=a.topic,
        topics=a.topics,
        verdict=a.verdict,
        group_by=a.group_by,
        limit=a.limit,
    ),
}

NOT_YET_PRINTED = {"status": STATUS_NOT_YET_PRINTED, "versions": VERSIONS_NOT_YET_PRINTED}

# `[error]` on stderr, as the dossier dispatcher prints them; each command's own refusals keep
# their stream.
_ERROR = ("[error] ", "stderr")
_BARE = ("", "stderr")
REFUSALS: dict[str, dict[type[Refusal], tuple[str, str]]] = {
    "status": {UsageRefused: _ERROR, DossierError: _ERROR},
    "snapshot": {NotFound: _ERROR, DossierError: _ERROR, VersionError: _ERROR},
    "versions": {DossierError: _ERROR, VersionError: _ERROR},
    "backups": {NotFound: _ERROR, DossierError: _ERROR},
    "sections": {NotFound: _BARE, UsageRefused: _BARE, DossierError: _ERROR},
    "outline": {NotFound: _BARE, DossierError: _ERROR},
    "brief": {NotFound: _BARE, UsageRefused: _BARE, DossierError: _ERROR},
    "acronyms-suggest": {NotFound: _BARE, DossierError: _ERROR},
    "check-evidence": {NotFound: ("", "stdout"), DossierError: _ERROR},
    "upkeep": {NotFound: _BARE, UsageRefused: _BARE, DossierError: _ERROR},
    "discover": {NotFound: _BARE, UsageRefused: _BARE, DossierError: _ERROR},
}
