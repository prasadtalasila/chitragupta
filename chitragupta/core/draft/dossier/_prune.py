"""Remove an `evidence.md` block for a citekey the draft no longer
cites (#701): a re-runnable, verifiable command instead of a free-form edit.

**Dry run by default.** `recorded - cited` cannot tell a cut citation
from a never-cited candidate that should stay, so `--apply` is opt-in
after a person reads the report, with no force flag.

**`evidence.md` only.** `sections.md` self-heals via its own derived
writer. `rejected.md` can never be touched: `recorded_but_uncited`
does not read it, an invariant by construction.
"""

from pathlib import Path

from chitragupta.core import results
from chitragupta.core.draft.dossier import EVIDENCE_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._citekeys import (
    citekeys_by_section,
    duplicate_evidence_keys,
    evidence_block_spans,
)
from chitragupta.core.draft.dossier._draft_fingerprint import recorded_but_uncited
from chitragupta.core.envelope import Envelope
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
    """Whether `key` may be pruned, and why not when it may not.

    The caller branches on the bool, never on message text, so rewording
    cannot silently break deletion. Each refusal says why. `recorded`
    separates "still cited" from "not recorded": inferring it from a
    missing `evidence.md` span would misreport a `sections.md`-only key.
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
    """Prune the named citekeys' `evidence.md` blocks, or every orphan
    when `citekeys` is None. Returns citekey -> what happened.

    Deletes by **line span**, never by matching reconstructed text (see
    `evidence_block_spans`).
    """
    target = dossier_dir(draft)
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
        path = target / EVIDENCE_MD
        # `newline=""` on both halves preserves line endings: universal
        # newlines silently converted a CRLF dossier to LF. Via `open()`
        # because `Path.read_text(newline=)` is 3.13+ and we support 3.12.
        # Line counts agree in both modes, so the spans still index.
        with path.open(encoding="utf-8", newline="") as handle:
            lines = handle.read().splitlines(keepends=True)
        kept = [line for index, line in enumerate(lines) if not _within(index, doomed)]
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write("".join(kept))
    return report


class DossierPrunePayload(Envelope, results.Noted):
    draft: str
    apply: bool
    results: dict[str, str]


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
    return DossierPrunePayload(draft=draft_relpath(path), apply=apply, results=outcomes)


def dossier_prune_verdict(payload: DossierPrunePayload) -> int:
    """1 only when a *named* citekey was refused; a bare run with nothing
    to do is clean."""
    refused = [
        key for key, outcome in payload["results"].items() if outcome not in (REMOVED, WOULD_REMOVE)
    ]
    return 1 if refused else 0
