"""`spec write`, and the copy of the signed text that a diff reads, as the sign-off records only
digests. The copy is trusted only while its digest is the recorded one. `spec write` never signs.
"""

import difflib
from pathlib import Path
from typing import Literal

from chitragupta.core import results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core._journal_steps import refuse_in_flight, write_draft_file
from chitragupta.core.draft.spec import (
    chapter_contexts,
    digest,
    parse,
    recorded_digest,
    spec_dir,
    spec_path,
)
from chitragupta.core.draft.spec._read import SpecProblems, read_spec
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import Conflict

SIGNED_MD = "spec.signed.md"
MOVED = "The outline changed since it was read. Read it again before you save."


class SpecWritePayload(Envelope, results.Noted):
    path: str
    digest: str
    state: Literal["signed", "unsigned", "changed"]


def signed_path(book: Path) -> Path:
    return spec_dir(book) / SIGNED_MD


def keep_signed_text(book: Path, text: str) -> None:
    write_atomically(signed_path(book), text)


def signed_text(book: Path) -> str | None:
    path = signed_path(book)
    if not path.is_file():
        return None
    kept = path.read_text(encoding="utf-8")
    return kept if digest(kept) == recorded_digest(book) else None


def changed_parts(book: Path, text: str) -> dict[str, str]:
    """Chapter id -> its part's id, for each chapter whose part (id, heading or brief) differs from
    the text that was signed. Empty with no trusted signed copy: nothing is known, so nothing is
    withdrawn.
    """
    signed = signed_text(book)
    if signed is None:
        return {}
    before, now = chapter_contexts(signed), chapter_contexts(text)
    return {
        chapter: part
        for chapter, (part, value) in now.items()
        if chapter in before and before[chapter][1] != value
    }


def changes_since_signed(signed: str | None, text: str) -> list[str] | None:
    if signed is None:
        return None
    return list(
        difflib.unified_diff(
            signed.splitlines(), text.splitlines(), "signed", "now", lineterm="", n=2
        )
    )


WRITE = Invocation("draft spec write", Positional("book", kind="path"), Option("base", "--base"))


@results.command(WRITE)
def build_spec_write(book: str, *, text: str, base: str | None = None) -> SpecWritePayload:
    """`text` is read by the caller: a builder never reads stdin."""
    before, _ = read_spec(Path(book))
    if base is not None and digest(before) != base:
        raise Conflict(MOVED)
    problems = parse(text)["problems"]
    if problems:
        raise SpecProblems(problems, spec_path(book))
    refuse_in_flight("The book outline", [spec_path(book)])
    recorded = recorded_digest(book)
    if recorded == digest(before) and not signed_path(Path(book)).is_file():
        keep_signed_text(Path(book), before)
    write_draft_file("The book outline", spec_path(book), text)
    now = digest(text)
    state = "unsigned" if recorded is None else "signed" if recorded == now else "changed"
    return SpecWritePayload(path=str(spec_path(book)), digest=now, state=state)
