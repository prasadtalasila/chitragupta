"""Step 1: the outline is signed, every chapter is accepted and the book has an author. The assembly
stops here for anything a person must decide.
"""

from chitragupta.core.draft.book._context import Context, Outcome, Stop
from chitragupta.core.draft.spec._commands import build_spec_status
from chitragupta.core.draft.unit._commands import build_unit_status

SIGNING = {
    "unsigned": "Nobody has signed this outline.",
    "changed": "The outline changed after it was signed.",
}


def _not_accepted(book: str) -> list[str]:
    rows = build_unit_status(book)["chapters"]
    return [
        f"{row['title']} ({row['id']}): {row['state']}"
        for row in rows
        if row["state"] != "accepted"
    ]


def check(ctx: Context) -> Outcome:
    book = str(ctx.book)
    state = build_spec_status(book)["state"]
    if state != "signed":
        raise Stop(f"{SIGNING[state]} Sign it on the Outline stage.", "outline")
    waiting = _not_accepted(book)
    if waiting:
        raise Stop(
            f"{len(waiting)} chapter(s) are not accepted.",
            "chapters",
            [f"Chapter not accepted: {line}" for line in waiting],
        )
    if not ctx.author:
        raise Stop(
            "The outline has no `- author:` line and no author was given. Nothing is invented.",
            "outline",
        )
    total = len(ctx.plan.units)
    return Outcome("ok", f"{total} of {total} chapters accepted, author {ctx.author}")
