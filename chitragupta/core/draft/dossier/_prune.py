"""Remove an `evidence.md` block for a citekey the draft no longer cites.

Dry run by default: nothing here can tell a cut citation from a never-cited candidate that should
stay, so `--apply` is opt-in after a person reads the report, with no force flag. `evidence.md`
only: `rejected.md` can never be touched, as `recorded_but_uncited` does not read it.
"""

from pathlib import Path

from chitragupta.core import results
from chitragupta.core._journal_steps import read_held, write_unchanged
from chitragupta.core.draft.dossier_files import EVIDENCE_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._citekeys import (
    citekeys_by_section,
    duplicate_evidence_keys,
    evidence_block_spans,
)
from chitragupta.core.draft.dossier._draft_fingerprint import recorded_but_uncited
from chitragupta.core.draft.dossier._upkeep_words import prunable, pruned
from chitragupta.core.envelope import Envelope
from chitragupta.core.failures import decoded
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound

REMOVED = "removed"
WOULD_REMOVE = "would remove"


def _verdict(
    key: str,
    orphaned: "dict[str, list[str]]",
    recorded: "set[str]",
    duplicates: "dict[str, int]",
) -> "tuple[bool, str]":
    """The caller branches on the bool, never on message text, so rewording cannot silently break
    deletion. `recorded` separates "still cited" from "not recorded".
    """
    if key not in orphaned:
        if key in recorded:
            return False, "still cited -- not an orphan"
        return False, "not recorded in this dossier"
    if "evidence" not in orphaned[key]:
        return False, "recorded only in sections.md -- run `dossier sections --citekeys --write`"
    if key in duplicates:
        return False, (
            f"{duplicates[key]} blocks for this key -- resolve the duplicate by hand first"
        )
    return True, "prunable"


def _within(index: int, spans: "list[tuple[int, int]]") -> bool:
    return any(start <= index < end for start, end in spans)


def prune_evidence(draft: Path, citekeys: "set[str] | None", apply: bool) -> dict[str, str]:
    """Every orphan when `citekeys` is None. Returns citekey -> what happened. Deletes by **line
    span**, never by matching reconstructed text.
    """
    target = dossier_dir(draft)
    path = target / EVIDENCE_MD
    # Before the spans are read: they are line numbers in these bytes.
    held = read_held(path)
    orphaned = recorded_but_uncited(draft)
    spans = evidence_block_spans(target)
    duplicates = duplicate_evidence_keys(target)
    recorded = set(spans) | {key for keys in citekeys_by_section(target).values() for key in keys}
    wanted = citekeys if citekeys is not None else set(orphaned)

    report: dict[str, str] = {}
    doomed: list[tuple[int, int]] = []
    for key in sorted(wanted):
        prunable, message = _verdict(key, orphaned, recorded, duplicates)
        report[key] = (REMOVED if apply else WOULD_REMOVE) if prunable else message
        if prunable:
            doomed.append(spans[key])

    if apply and doomed:
        lines = decoded(held or b"", path).splitlines(keepends=True)
        kept = [line for index, line in enumerate(lines) if not _within(index, doomed)]
        write_unchanged("The prune", path, held, "".join(kept).encode("utf-8"))
    return report


def _said(outcomes: dict[str, str], apply: bool, named: bool) -> str:
    left = {key: why for key, why in outcomes.items() if why not in (REMOVED, WOULD_REMOVE)}
    gone = len(outcomes) - len(left)
    head = pruned(gone) if apply and gone else prunable(gone, 0 if named else len(left))
    return " ".join([head, *(f"{key}: {why}." for key, why in left.items() if named)])


class DossierPrunePayload(Envelope, results.Noted):
    draft: str
    apply: bool
    results: dict[str, str]
    said: str


PRUNE = Invocation(
    "draft dossier prune",
    Positional("draft", kind="path"),
    Option("citekeys", "--citekey", kind="append"),
    Flag("apply", "--apply"),
)


@results.command(PRUNE)
def build_dossier_prune(
    draft: str, citekeys: "list[str] | None" = None, *, apply: bool = False
) -> DossierPrunePayload:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    outcomes = prune_evidence(path, set(citekeys) if citekeys else None, apply)
    return DossierPrunePayload(
        draft=draft_relpath(path),
        apply=apply,
        results=outcomes,
        said=_said(outcomes, apply, bool(citekeys)),
    )


def dossier_prune_verdict(payload: DossierPrunePayload) -> int:
    """1 only when a *named* citekey was refused; a bare run with nothing to do is clean."""
    refused = [
        key for key, outcome in payload["results"].items() if outcome not in (REMOVED, WOULD_REMOVE)
    ]
    return 1 if refused else 0
