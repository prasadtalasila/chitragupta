"""`dossier apply-renames` and `prune`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, err, out
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._prune import DossierPrunePayload, build_dossier_prune
from chitragupta.core.draft.dossier._renames import (
    DossierApplyRenamesPayload,
    build_dossier_apply_renames,
)
from chitragupta.core.refusals import NotFound


def apply_renames_lines(payload: DossierApplyRenamesPayload) -> Iterator[Line]:
    applied, refused = payload["applied"], payload["refused"]
    if not applied and not refused:
        yield out("No recorded rename applies to this draft.\n")
    for key in payload["dropped"]:
        yield out(f"removed {key} from rejected.md: the draft cites or keeps its new key\n")
    for reason in refused.values():
        yield err(f"[refused] {reason}; handle it as missing.\n")
    for item in applied:
        yield out(f"renamed {item['old']} -> {item['new']} in {len(item['files'])} file(s)\n")
    if any(not item["same_pdf"] for item in applied):
        yield out(
            "re-check quotes, a renamed paper's PDF changed: "
            f"chitragupta review quotation {payload['draft']}\n"
        )


def prune_lines(payload: DossierPrunePayload) -> Iterator[Line]:
    if not payload["results"]:
        yield out(f"{payload['draft']}: nothing recorded-but-uncited to prune.\n")
        return
    for key, outcome in payload["results"].items():
        yield out(f"  `{key}`: {outcome}\n")
    if not payload["apply"]:
        yield out("Dry run -- pass --apply to write.\n")


COMMANDS = {
    "apply-renames": Command(
        build_dossier_apply_renames,
        lambda a: build_dossier_apply_renames(a.draft),
        apply_renames_lines,
        {DossierError: ERROR},
    ),
    "prune": Command(
        build_dossier_prune,
        lambda a: build_dossier_prune(a.draft, a.citekey, apply=a.apply),
        prune_lines,
        {NotFound: ("", "stdout"), DossierError: ERROR},
    ),
}
