"""`dossier apply-renames` and `prune`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, err, out, stdout_of
from chitragupta.core.draft.dossier._prune import DossierPrunePayload
from chitragupta.core.draft.dossier._renames import DossierApplyRenamesPayload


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


def render_apply_renames(payload: DossierApplyRenamesPayload) -> str:
    return stdout_of(apply_renames_lines(payload))


def prune_lines(payload: DossierPrunePayload) -> Iterator[Line]:
    if not payload["results"]:
        yield out(f"{payload['draft']}: nothing recorded-but-uncited to prune.\n")
        return
    for key, outcome in payload["results"].items():
        yield out(f"  `{key}`: {outcome}\n")
    if not payload["apply"]:
        yield out("Dry run -- pass --apply to write.\n")


def render_prune(payload: DossierPrunePayload) -> str:
    return stdout_of(prune_lines(payload))
