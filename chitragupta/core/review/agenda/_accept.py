"""The considered-and-accepted record: what keeps a surfaced judgement item off the next worklist,
and which classes may have one. The agenda still recomputes from the aids every run; `item_id`
hashes the matched span, so a reworded claim gets a new id and returns to the worklist.

`misquoted` deliberately may not be accepted (#775): an `absent` finding may be a fabricated quote,
and its identity is keyed on the quote, not the draft, so it can become newly true with the quote
unchanged and an acceptance would hide it. A new class must decide: tests derive the refused set
from `_items.CLASSES`.
"""

import contextlib
import json
import shlex
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from chitragupta.core import _file_lock, review
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.refusals import Refusal, UsageRefused, WriterBusy

T = TypeVar("T")

# Not derived from `Item.unattended`, which says whether a tool may act,
# not whether a person has a judgement to record.
ACCEPTABLE = (
    "verbatim-run",
    "claim-support",
    "uncited-claim",
    "unsupported-claim",
    "reader-correction",
    "reader-wording",
)

# `<stem>.accepted.json`: `review.report_path` refuses names outside `review.AIDS`, and this is no
# aid's report.
SUFFIX = "accepted"


class NotAcceptable(UsageRefused, ValueError):
    pass


class RecordUnreadable(NotAcceptable):
    """An unreadable record is never rewritten."""

    REASON = "record_unreadable"


class RecordUnwritable(Refusal):
    REASON = "not_written"
    http_status = 500


@dataclass
class AcceptedSource:
    """Degrades to absent: an unreadable record suppresses nothing, so the cost is a re-judgement,
    never a hidden finding.
    """

    available: bool = False
    records: list[dict] = field(default_factory=list)
    reason: str | None = None


def accepted_path(draft: Path) -> Path:
    return review.report_dir(draft) / f"{Path(draft).stem}.{SUFFIX}.json"


def lock_path(draft: Path) -> Path:
    return review.report_dir(draft) / f"{Path(draft).stem}.{SUFFIX}.lock"


WAIT_SECONDS = 60.0


@contextlib.contextmanager
def locked(draft: Path) -> Iterator[None]:
    """For each writer of the record, from reading what it decides by to writing. Never held during
    a render, and always taken after a reader report's own lock.
    """
    try:
        with _file_lock.waited(lock_path(draft), WAIT_SECONDS):
            yield
    except _file_lock.Busy as busy:
        raise WriterBusy(
            "Another command is writing what was accepted in this draft; run this again."
        ) from busy


def load(draft: Path) -> AcceptedSource:
    path = accepted_path(draft)
    if not path.is_file():
        return AcceptedSource()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return AcceptedSource(reason=f"{path}: {exc}")
    records = payload.get(SUFFIX) if isinstance(payload, dict) else None
    if not isinstance(records, list):
        return AcceptedSource(reason=f"{path}: no '{SUFFIX}' list -- not an acceptance record")
    kept = [row for row in records if isinstance(row, dict) and isinstance(row.get("id"), str)]
    return AcceptedSource(available=True, records=kept)


def accepted_ids(source: AcceptedSource) -> set[str]:
    return {record["id"] for record in source.records}


def partition(items: list, source: AcceptedSource) -> tuple[list, list]:
    """`(kept, suppressed)`, in the caller's order: a filter must not renumber what it did not
    remove.
    """
    ids = accepted_ids(source)
    kept = [item for item in items if item.id not in ids]
    suppressed = [item for item in items if item.id in ids]
    return kept, suppressed


def accept_command(draft: Path, ids: list[str], flag: str = "--accept") -> str:
    flags = [word for item_id in ids for word in (flag, item_id)]
    parts = ["python", "-m", "chitragupta.review", "agenda", str(draft), *flags]
    return shlex.join(parts)


def _record(item) -> dict:
    """Only the id decides suppression; the other fields keep the decision auditable without the
    agenda that raised it.
    """
    return {
        "id": item.id,
        "class": item.cls,
        "section": item.section,
        "citekey": item.citekey,
        "summary": item.summary,
    }


def _resolve(item_id: str, by_id: dict) -> object:
    item = by_id.get(item_id)
    if item is None:
        raise NotAcceptable(
            f"No agenda item `{item_id}` for this draft. Ids come from the "
            "worklist this command files; run it without --accept first."
        )
    if item.cls not in ACCEPTABLE:
        raise NotAcceptable(
            f"`{item_id}` is a {item.cls} item, which cannot be accepted. "
            f"Only {', '.join(ACCEPTABLE)} are surfaced for a judgement a "
            "person records; every other class describes something to "
            "repair, not to decide about."
        )
    return item


def readable(draft: Path) -> AcceptedSource:
    source = load(draft)
    if source.reason:
        raise RecordUnreadable(
            f"The acceptance record is unreadable ({source.reason}), so this "
            "run will not rewrite it. Repair or delete the file; every "
            "accepted item is on the worklist again until you do."
        )
    return source


def accept(draft: Path, items: list, ids: list[str], command: str) -> list[str]:
    """Raises `NotAcceptable` before writing, so a mistyped id leaves the record untouched."""
    source = readable(draft)
    by_id = {item.id: item for item in items}
    known = accepted_ids(source)
    records, messages = list(source.records), []
    for item_id in ids:
        if item_id in known:
            messages.append(f"`{item_id}` was already accepted -- nothing to do.")
            continue
        item = _resolve(item_id, by_id)
        records.append(_record(item))
        known.add(item_id)
        messages.append(f"accepted `{item_id}` [{item.cls}]: {item.summary}")
    write(draft, records, command)
    return messages


def apply(draft: Path, agenda, ids: Sequence[str]) -> list[str]:
    """Raises `NotAcceptable` before writing. Takes the built `Agenda`, so this module stays a
    leaf.
    """
    # Resolved against `items + suppressed`, so a re-accepted id says "already accepted". Stale
    # items are excluded: a run whose words changed is not the one a person judged.
    ids = list(ids)
    return accept(draft, agenda.items + agenda.suppressed, ids, accept_command(draft, ids))


def write(draft: Path, records: list[dict], command: str) -> Path:
    """No date, so identical histories produce byte-identical files. Whole or not at all: a torn
    record would put every accepted judgement back on the worklist.
    """
    payload = review.envelope(draft, "agenda", command)
    payload[SUFFIX] = records
    path = accepted_path(draft)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(path, json.dumps(payload, indent=2) + "\n")
    except OSError as exc:
        raise RecordUnwritable(f"The acceptance record {path} was not written: {exc}") from exc
    return path


def renamed(draft: Path, ids: Mapping[str, str], filing: Callable[[], T]) -> T:
    """`filing` gives accepted findings the new ids. The record holds both ids while it runs,
    so a failure in it loses no judgement.
    """
    if not ids:
        return filing()
    source = readable(draft)
    old = [record for record in source.records if record["id"] in ids]
    if not old:
        return filing()
    new = [{**record, "id": ids[record["id"]]} for record in old]
    write(draft, [*source.records, *new], accept_command(draft, [each["id"] for each in new]))
    filed = filing()
    unaccept(draft, [record["id"] for record in old])
    return filed


def check_unaccept(draft: Path, ids: Sequence[str], accepting: Sequence[str] = ()) -> None:
    """Asked before anything is written, so a refused run writes no acceptance either."""
    if not ids:
        return
    known = accepted_ids(readable(draft)) | set(accepting)
    missing = [item_id for item_id in ids if item_id not in known]
    if missing:
        raise NotAcceptable(
            f"`{missing[0]}` is not in this draft's acceptance record, so there "
            "is nothing to un-accept. The ids accepted are listed under the "
            "agenda's accepted items."
        )


def unaccept(draft: Path, ids: Sequence[str]) -> list[str]:
    """Raises `NotAcceptable` before writing for an id the record lacks."""
    check_unaccept(draft, ids)
    source = readable(draft)
    kept = [record for record in source.records if record["id"] not in ids]
    write(draft, kept, accept_command(draft, list(ids), "--unaccept"))
    return [
        f"un-accepted `{item_id}`: the agenda raises it again while its words are unchanged"
        for item_id in ids
    ]
