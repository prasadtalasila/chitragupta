"""Read-only ledger inspection: `python -m chitragupta.corpus ledger`.

Not a `sync --inspect` flag: `sync` holds the write lock (an inspect would
exit 2 mid-run) and needs bibtexparser, while this takes no lock and runs
under bare python3. No argument is a filesystem path, so no content
confinement is needed.
"""

from chitragupta.core.corpus.ledger_find import DEFAULT_LIMIT, FIELDS, SORTS
from chitragupta.core.corpus.ledger_view import (
    ROW_FIELDS,
    STATUSES,
    LedgerCollections,
    LedgerFailures,
    LedgerFound,
    LedgerItem,
    LedgerItems,
    LedgerPayload,
    LedgerRow,
    LedgerSummary,
    build_ledger,
)
from chitragupta.core.progname import prog_for

BUILD = build_ledger  # pylint: disable=invalid-name

_STATUS_LABELS = {
    "parsed": "parsed",
    "no_pdf": "no PDF attachment",
    "discovered": "found, not yet parsed",
    "parse_failed": "failed",
}


def main(argv: "list[str] | None" = None) -> int:

    from chitragupta.cli.help_format import ClickParser

    parser = ClickParser(
        prog=f"{prog_for('corpus')} ledger",
        description="Show what the corpus layer holds. Read-only, takes no lock, "
        "and runs with the bare system python3.",
    )
    parser.add_argument("--list", action="store_true", help="List every item")
    parser.add_argument(
        "--status", help=f"List only items with this status ({', '.join(STATUSES)})"
    )
    parser.add_argument("--citekey", help="Show one item in full")
    parser.add_argument(
        "--collection",
        metavar="NAME",
        help="List only items in this Zotero collection, or one beneath it (docs/ZOTERO.md)",
    )
    parser.add_argument(
        "--collections",
        action="store_true",
        help="List every collection the corpus holds, and stop",
    )
    _search_arguments(parser)
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    args = parser.parse_args(argv)

    from chitragupta.cli._run import run

    return run(
        "corpus ledger",
        lambda: build_ledger(
            citekey=args.citekey,
            status=args.status,
            collection=args.collection,
            list_all=args.list,
            collections=args.collections,
            find=args.find,
            field=args.field,
            author=args.author,
            sort=args.sort,
            desc=args.desc,
            grouped=args.grouped,
            limit=args.limit,
        ),
        render_text,
        as_json=args.json,
    )


def _search_arguments(parser) -> None:
    parser.add_argument(
        "--find",
        metavar="TEXT",
        help="List only items where every word of TEXT is in the citekey, title or an author",
    )
    parser.add_argument(
        "--in",
        dest="field",
        choices=FIELDS,
        default="all",
        help="Which field --find searches (default: all)",
    )
    parser.add_argument(
        "--author", metavar="NAME", help="List only this author's items, by exact name"
    )
    parser.add_argument(
        "--sort",
        choices=SORTS,
        help="Order the list by this column (default: match with --find, else citekey)",
    )
    parser.add_argument("--desc", action="store_true", help="Reverse the order")
    parser.add_argument(
        "--grouped",
        action="store_true",
        help="With --find: the matching citekeys, authors and titles, each group counted",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"With --grouped: show at most this many per group (default: {DEFAULT_LIMIT})",
    )


def render_text(payload: LedgerPayload) -> str:
    view = payload["view"]
    if view == "summary":
        return _summary(payload)
    if view == "item":
        return _item(payload)
    if view == "items":
        return _items(payload)
    if view == "found":
        return _found(payload)
    if view == "collections":
        return _collections(payload)
    return f"{payload['message']}\n"


def _row_lines(row: LedgerRow) -> str:
    lines = [f"  {row['citekey']}\n"]
    for field in ROW_FIELDS:
        if row[field]:
            lines.append(f"      {field:<13} {row[field]}\n")
    return "".join(lines)


def _item(payload: LedgerItem) -> str:
    if payload["row"] is None:
        return f"{payload['citekey']} is not in the ledger.\n"
    return _row_lines(payload["row"])


def _items(payload: LedgerItems) -> str:
    rows = payload["rows"]
    if not rows:
        if payload.get("find") is not None:
            return f"No items match {payload['find']!r}.\n"
        if payload.get("author") is not None:
            return f"No items by {payload['author']!r}.\n"
        if payload["collection"] is None:
            return f"No items with status {payload['status']!r}.\n"
        return f"No items in collection {payload['collection']!r}.\n"
    return "".join(_row_lines(row) for row in rows) + f"\n  {len(rows)} item(s).\n"


def _group(name: str, total: int, shown: int) -> str:
    return f"{name}: {total}, the first {shown}\n" if shown < total else f"{name}: {total}\n"


def _titled(rows: list[LedgerRow]) -> str:
    return "".join(f"  {row['citekey']}  {row['title'] or ''}".rstrip() + "\n" for row in rows)


def _found(payload: LedgerFound) -> str:
    counts = payload["counts"]
    authors = "".join(
        f"  {author['name']}  {author['papers']} paper(s)\n" for author in payload["authors"]
    )
    return (
        _group("Citekeys", counts["citekeys"], len(payload["citekeys"]))
        + _titled(payload["citekeys"])
        + _group("Authors", counts["authors"], len(payload["authors"]))
        + authors
        + _group("Titles", counts["titles"], len(payload["titles"]))
        + _titled(payload["titles"])
    )


def _collections(payload: LedgerCollections) -> str:
    return "".join(f"{line}\n" for line in payload["lines"])


def _summary(payload: LedgerSummary) -> str:
    if not payload["total"]:
        return (
            f"Ledger at {payload['ledger']} is empty.\n"
            "Run `python -m chitragupta.corpus sync` to populate it from your bib file.\n"
        )
    text = (
        f"Ledger: {payload['ledger']}   ({payload['total']} item(s) from {payload['bib_file']})\n\n"
    )
    counts = payload["counts"]
    for status, label in _STATUS_LABELS.items():
        if counts.get(status):
            text += f"  {counts[status]:>4}  {label}\n"
    return text + _attention(payload["failures"])


def _attention(failures: LedgerFailures) -> str:
    if failures["deterministic"]:
        return (
            f"\n  {failures['deterministic']} item(s) need attention -- not retried "
            "automatically.\n  Fix or remove the PDF, or re-run "
            "`python -m chitragupta.corpus sync --reparse`.\n"
            "  See which: python -m chitragupta.corpus ledger --status parse_failed\n"
        )
    if failures["transient"]:
        return (
            f"\n  {failures['transient']} item(s) failed for a transient reason "
            "and will be retried on the next sync.\n"
        )
    return "\n  Nothing needs attention.\n"
