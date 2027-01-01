"""`draft style fix`, `dismiss` and `restore`: a person acting on one style finding by its id."""

from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core.failures import decoded
from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core.journal import read_held, refuse_in_flight, write_unchanged
from chitragupta.core.draft.style import (
    _dismissed,
    check as style_check,
    fix as style_fix,
    fixed as style_fixed,
)
from chitragupta.core.draft.citation_gate import GatePayload, build_gate
from chitragupta.core.draft.dossier import STYLE_FIXED_MD, dossier_dir
from chitragupta.core.draft.dossier._rollback import take_cli_snapshot
from chitragupta.core.draft.style._dismissed import DismissedRow
from chitragupta.core.draft.style.occurrences import sentence_at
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
    # None when the dossier has no new row of it.
    by: Literal["person", "agent"] | None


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
    Option("language", "--language"),
)
RESTORE = Invocation(
    "draft style restore",
    Positional("draft", kind="path"),
    Positional("id"),
)


def _hiding() -> str:
    return f" Your preferences may be hiding it; see `{prog_for('draft')} preferences list`."


def _findings(
    draft: Path, ident: str, language: str | None = None
) -> list[style_check.StyleFinding]:
    """Without Vale, an id is refused for that."""
    try:
        report = style_check.check(draft, language, propose=False)
    except UnicodeDecodeError:
        raise
    except (OSError, ValueError) as exc:
        raise UsageRefused(str(exc)) from exc
    found = any(
        finding["id"] == ident or any(o["id"] == ident for o in finding["occurrences"])
        for finding in report["findings"]
    )
    failed = report["vale_error"] or report["spelling_error"]
    if not found and (failed or report["silenced"]):
        why = f" {failed}" if failed else _hiding()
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


class StyleFixPlan(NamedTuple):
    text: str
    edits: list[style_fix.Edit]
    skipped: list[style_fix.Skipped]


def plan_style_fix(draft: Path, ident: str, with_: str | None = None) -> StyleFixPlan:
    """What a fix would change in the draft as it is now."""
    # Read before the check, which reads the draft itself: an edit between the two is refused too.
    # Bytes, not `read_text`: a CRLF draft keeps its line endings.
    raw = read_held(draft) or b""
    findings = _findings(draft, ident)
    text = decoded(raw, draft)
    return StyleFixPlan(text, *style_fix.plan(findings, ident, with_))


@results.command(FIX)
def build_style_fix(draft: str, id: str, with_: str | None = None) -> StyleFixPayload:  # pylint: disable=redefined-builtin
    """Writes the draft once, after a snapshot when it has a dossier, then gates it; a failing gate
    is reported and the fix kept, as a save is.
    """
    path = Path(draft)
    text, edits, skipped = plan_style_fix(path, id, with_)
    fixed = style_fix.applied(text, edits)
    refuse_in_flight("The style fix", [path, dossier_dir(path) / STYLE_FIXED_MD])
    snapshot = _snapshot(path)
    write_unchanged("The style fix", path, text.encode("utf-8"), fixed.encode("utf-8"))
    by = style_fixed.record(path, text, edits)
    return StyleFixPayload(
        draft=draft,
        changed=_changes(edits, text, fixed),
        skipped=[StyleFixSkip(id=s.id, reason=s.reason) for s in skipped],
        snapshot=snapshot,
        gate=build_gate([draft], write_scope=READ),
        by=by,
    )


@results.command(DISMISS)
def build_style_dismiss(
    draft: str,
    id: str,  # pylint: disable=redefined-builtin
    reason: str | None = None,
    language: str | None = None,
) -> StyleDismissPayload:
    path = Path(draft)
    if "." not in id:
        raise UsageRefused(f"{id} is a group id; dismiss each occurrence id under it.")
    finding, occurrence = _dismissed.find(_findings(path, id, language), id)
    sentence = sentence_at(
        path.read_text(encoding="utf-8"), occurrence["line"], occurrence.get("column")
    )
    row = _dismissed.dismiss(path, finding, occurrence, sentence, reason)
    return StyleDismissPayload(draft=draft, dismissed=row)


@results.command(RESTORE)
def build_style_restore(draft: str, id: str) -> StyleRestorePayload:  # pylint: disable=redefined-builtin
    return StyleRestorePayload(draft=draft, restored=_dismissed.restore(Path(draft), id))
