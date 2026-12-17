"""Step 6: the citation gate on `book.tex`, never on a fragment."""

from chitragupta.core.draft.book._compose import BOOK_TEX
from chitragupta.core.draft.book._context import Context, Outcome, Stop
from chitragupta.core.draft.citation_gate import build_gate


def gate(ctx: Context) -> Outcome:
    checked = build_gate([str(ctx.folder / BOOK_TEX)])["files"][0]
    if checked["ok"]:
        return Outcome("ok", f"{checked['citations']} citations, 0 unknown")
    lines = [
        f"Line {key['line']}: {key['citekey']}" + (f" ({key['status']})" if key["status"] else "")
        for key in checked["unknown"]
    ]
    raise Stop(
        f"{BOOK_TEX} cites {len(lines)} key(s) the ledger cannot support.", "chapters", lines
    )
