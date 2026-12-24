"""`draft style fix`, `dismiss` and `restore`: a person acting on one style finding by its id."""

from pathlib import Path
from typing import TypedDict

from chitragupta.core import results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft import style_check, style_dismissed, style_fix, style_fixed
from chitragupta.core.draft.citation_gate import GatePayload, build_gate
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._rollback import take_cli_snapshot
from chitragupta.core.draft.style_dismissed import DismissedRow
from chitragupta.core.draft.style_occurrences import sentence_at
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import UsageRefused


class StyleFixChange(TypedDict):
    id: str
    line: int
    before: str
    after: str


class StyleFixSkip(TypedDict):
    id: str
    reason: str


class StyleFixPayload(Envelope, results.Noted):
    draft: str
    changed: list[StyleFixChange]
    skipped: list[StyleFixSkip]
    snapshot: str | None
    gate: GatePayload


class StyleDismissPayload(Envelope, results.Noted):
    draft: str
    dismissed: DismissedRow


class StyleRestorePayload(Envelope, results.Noted):
    draft: str
    restored: DismissedRow


FIX = Invocation(
    "draft style fix",
    Positional("draft", kind="path"),
    Positional("id"),
    Option("with_", "--with"),
)
DISMISS = Invocation(
    "draft style dismiss",
    Positional("draft", kind="path"),
    Positional("id"),
    Option("reason", "--reason"),
)
RESTORE = Invocation(
    "draft style restore",
    Positional("draft", kind="path"),
    Positional("id"),
)

_HIDING = " Your preferences may be hiding it; see `python -m chitragupta.draft preferences list`."


def _hiding(draft: Path) -> str:
    """Empty for a draft that cannot be checked: the caller is already refusing."""
    try:
        return _HIDING if style_check.check(draft, propose=False)["silenced"] else ""
    except (OSError, ValueError):
        return ""


def _findings(draft: Path, ident: str) -> list[style_check.StyleFinding]:
    """Without Vale, an id is refused for that."""
    try:
        report = style_check.check(draft, propose=False)
    except (OSError, ValueError) as exc:
        raise UsageRefused(str(exc)) from exc
    found = any(
        finding["id"] == ident or any(o["id"] == ident for o in finding["occurrences"])
        for finding in report["findings"]
    )
    if not found and (report["vale_error"] or report["silenced"]):
        why = f" {report['vale_error']}" if report["vale_error"] else _HIDING
        raise UsageRefused(f"No style finding has the id {ident}.{why}")
    return report["findings"]


def _snapshot(draft: Path) -> str | None:
    folder = dossier_dir(draft)
    if not folder.is_dir() or not any(path.is_file() for path in folder.iterdir()):
        return None
    return take_cli_snapshot(draft, "style-fix").label


def _changes(edits: list[style_fix.Edit], before: str, after: str) -> list[StyleFixChange]:
    old, new = before.split("\n"), after.split("\n")
    return [
        StyleFixChange(
            id=edit.occurrence["id"],
            line=edit.occurrence["line"],
            before=old[edit.occurrence["line"] - 1].rstrip("\r"),
            after=new[edit.occurrence["line"] - 1].rstrip("\r"),
        )
        for edit in edits
    ]


@results.command(FIX)
def build_style_fix(draft: str, id: str, with_: str | None = None) -> StyleFixPayload:  # pylint: disable=redefined-builtin
    """Writes the draft once, after a snapshot when it has a dossier, then gates it; a failing gate
    is reported and the fix kept, as a save is.
    """
    path = Path(draft)
    findings = _findings(path, id)
    # Bytes, not `read_text`: a CRLF draft keeps its line endings.
    text = path.read_bytes().decode("utf-8")
    edits, skipped = style_fix.plan(findings, id, with_)
    fixed = style_fix.applied(text, edits)
    snapshot = _snapshot(path)
    write_atomically(path, fixed.encode("utf-8"))
    style_fixed.record(path, text, edits)
    return StyleFixPayload(
        draft=draft,
        changed=_changes(edits, text, fixed),
        skipped=[StyleFixSkip(id=s.id, reason=s.reason) for s in skipped],
        snapshot=snapshot,
        gate=build_gate([draft], write_scope=READ),
    )


@results.command(DISMISS)
def build_style_dismiss(draft: str, id: str, reason: str | None = None) -> StyleDismissPayload:  # pylint: disable=redefined-builtin
    path = Path(draft)
    if "." not in id:
        raise UsageRefused(f"{id} is a group id; dismiss each occurrence id under it.")
    finding, occurrence = style_dismissed.find(_findings(path, id), id)
    sentence = sentence_at(
        path.read_text(encoding="utf-8"), occurrence["line"], occurrence.get("column")
    )
    row = style_dismissed.dismiss(path, finding, occurrence, sentence, reason)
    return StyleDismissPayload(draft=draft, dismissed=row)


@results.command(RESTORE)
def build_style_restore(draft: str, id: str) -> StyleRestorePayload:  # pylint: disable=redefined-builtin
    path = Path(draft)
    try:
        row = style_dismissed.restore(path, id)
    except style_dismissed.NotDismissed as exc:
        raise UsageRefused(f"{exc}{_hiding(path)}") from exc
    return StyleRestorePayload(draft=draft, restored=row)
