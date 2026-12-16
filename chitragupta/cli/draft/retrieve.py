"""`python -m chitragupta.draft retrieve`: `search` and `evidence`.

The builders are in `chitragupta/core/draft/retrieve.py`. A real
entrypoint replaced the skills' `python -c` one-liners so the output
shape, `--log` and `--chars` are documented. Its stdout is a contract
genre skills parse; every note goes to stderr.
"""

import argparse
import sys
from collections.abc import Iterator

from chitragupta.cli.help_format import ClickParser
from chitragupta.core import events
from chitragupta.core.corpus.ledger import NoLedger
from chitragupta.core.draft.figure_refs import FigureRefs
from chitragupta.core.draft.retrieval_iterative import Y_PREV_MAX_CHARS
from chitragupta.core.draft.retrieve import (
    EVIDENCE_CHARS,
    EVIDENCE_WINDOWS,
    PASSAGE,
    SHOWN,
    RetrieveEvidencePayload,
    RetrieveSearchPayload,
    YPrevRefused,
    build_retrieve_evidence,
    build_retrieve_search,
)
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, UsageRefused, WriteScopeRefused

BUILDS = {  # pylint: disable=invalid-name
    "search": build_retrieve_search,
    "evidence": build_retrieve_evidence,
}

# No ledger and an unknown collection print bare; the other two after
# `[error]`. All on stderr, so stdout carries results or nothing.
CATCH = (NoLedger, UsageRefused, NotFound, WriteScopeRefused)
REFUSALS = {YPrevRefused: ("[error] ", "stderr"), NotFound: ("[error] ", "stderr")}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} retrieve",
        description="BM25 retrieval over the synced corpus. Read-only, takes no "
        "lock, and runs with the bare system python3.",
        epilog="`search` ranks the corpus and hands back a snippet to judge each "
        "candidate on. `evidence` zooms in on one document you already care "
        "about. Neither is a stage: nothing has to call evidence.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_search = sub.add_parser("search", help="Rank the corpus and return a snippet per candidate")
    p_search.add_argument("query")
    p_search.add_argument("--k", type=int, default=5, help="Results to return (default 5)")
    p_search.add_argument("--chars", type=int, default=500, help="Snippet size (default 500)")
    p_search.add_argument(
        "--unit",
        choices=("document", "passage"),
        default="document",
        help="What a result is (#769). `document` ranks whole sources and cuts a "
        "--chars window out of each afterwards, one result per source. `passage` "
        "ranks the corpus layer's reading-ordered paragraphs and hands back the "
        "paragraph that scored, with its page -- capped per source so one paper "
        "cannot fill the page. Scores from the two are on different scales and "
        "must not be compared",
    )
    p_search.add_argument(
        "--collection",
        help="Only items in this collection or beneath it: a slug path, or a display path "
        "with '/' (`corpus ledger --collections` lists both); an unknown one exits 2",
    )
    p_search.add_argument(
        "--y-prev",
        metavar="TEXT",
        help="A hand-edited section's own prose (FEATURE-ROADMAP.md's E4: "
        "ITER-RETGEN with a human in the generation slot). Appended to the "
        "query for a second retrieval round, merged with the first and "
        f"capped back to --k. Bounded to {Y_PREV_MAX_CHARS} "
        "characters explicitly; omit for an ordinary single-round search",
    )

    p_evidence = sub.add_parser(
        "evidence", help="The passages of one document that bear on the query"
    )
    p_evidence.add_argument("query")
    p_evidence.add_argument("--citekey", required=True)
    p_evidence.add_argument(
        "--chars", type=int, default=EVIDENCE_CHARS, help=f"Window size (default {EVIDENCE_CHARS})"
    )
    p_evidence.add_argument(
        "--windows",
        type=int,
        default=EVIDENCE_WINDOWS,
        help=f"Passages to return (default {EVIDENCE_WINDOWS})",
    )

    for each in (p_search, p_evidence):
        each.add_argument(
            "--log",
            metavar="DRAFT",
            help="Record this call in DRAFT's dossier (content/dossiers/...), so the "
            "cost of retrieval for this draft is measured rather than estimated",
        )
        each.add_argument(
            "--origin",
            choices=("declared", "extended", "reground"),
            help="With --log: this query came verbatim from outline.md "
            "(declared), was added because a declared section came up "
            "thin (extended), or is a --y-prev re-grounding round after a "
            "hand edit (reground). Omit for a call outline.md had no say in",
        )
        each.add_argument("--json", action="store_true", help="Machine-readable output")
    p_search.add_argument(
        "--section",
        metavar="HEADING",
        help="With --log: the draft heading this query was run for, so review "
        "coverage can show what it found beside that section",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import print_document, print_refusal, render_event
    from chitragupta.core.verdicts import exit_code

    def show(event: events.Event) -> None:
        if event.get("kind") == SHOWN:
            _write_shown(event["payload"], args.json)
        else:
            render_event(event, as_json=args.json)

    with events.sink(show):
        try:
            payload = _build(args)
        except CATCH as exc:
            return print_refusal(exc, REFUSALS, as_json=args.json)
    if args.json:
        print_document(payload)
    else:
        sys.stdout.writelines(_logged_lines(payload))
    if payload["log_error"]:
        print(f"  [not logged] {payload['log_error']}", file=sys.stderr)
    return exit_code(f"draft retrieve {args.command}", payload)


def _build(args: argparse.Namespace) -> RetrieveSearchPayload | RetrieveEvidencePayload:
    if args.command == "evidence":
        return build_retrieve_evidence(
            args.query,
            citekey=args.citekey,
            chars=args.chars,
            windows=args.windows,
            log=args.log,
            origin=args.origin,
        )
    return build_retrieve_search(
        args.query,
        k=args.k,
        chars=args.chars,
        unit=args.unit,
        collection=args.collection,
        y_prev=args.y_prev,
        log=args.log,
        origin=args.origin,
        section=args.section,
    )


def _write_shown(payload: RetrieveSearchPayload | RetrieveEvidencePayload, as_json: bool) -> None:
    """Written as each line was printed, so a line that cannot be encoded
    still leaves the lines before it. Under `--json`, the stderr note alone."""
    if as_json:
        _note_missing(payload)
    elif "passages" in payload:
        sys.stdout.writelines(_evidence_lines(payload))
    else:
        if payload["y_prev_truncated"]:
            sys.stdout.write(_Y_PREV_CUT)
        _note_missing(payload)
        sys.stdout.writelines(_search_lines(payload))


def _note_missing(payload: RetrieveSearchPayload | RetrieveEvidencePayload) -> None:
    if payload.get("missing_parsed"):
        print(_missing_parsed_note(payload["missing_parsed"]), file=sys.stderr)


_Y_PREV_CUT = (
    f"  [note] --y-prev was cut to {Y_PREV_MAX_CHARS} "
    "characters before it was appended to the query.\n"
)

_JUDGE = (
    "\n  Judge each snippet yourself -- a high score means the query's "
    "words are in the document, not that it supports your claim. Run "
    "`evidence --citekey <key>` where a snippet is not enough to decide.\n",
    "\n  Each hit is the paragraph that scored, verbatim -- judge it "
    "yourself. A high score means your words are in that paragraph, not "
    "that it supports your claim.\n",
)


def _missing_parsed_note(count: int) -> str:
    """The next sync re-parses a missing file
    (`ledger_upsert._parse_outputs_present`)."""
    return (
        f"  [note] {count} parsed source(s) have no parsed text on disk and "
        "were ranked on their title alone; `python -m chitragupta.corpus "
        "sync` re-parses them."
    )


def _search_lines(payload: RetrieveSearchPayload) -> Iterator[str]:
    passage = payload["unit"] == PASSAGE
    if not payload["results"]:
        yield "No results.\n"
    for hit in payload["results"]:
        if not passage:
            yield f"\n{hit['citekey']}  (score {hit['score']:.1f})\n"
        else:
            where = f"p.{hit['page']}" if hit["page"] else f"passage {hit['passage_index']}"
            yield f"\n{hit['citekey']}  (score {hit['score']:.1f}, {where})\n"
        yield f"  {hit['title']}\n"
        yield f"  {hit['text']}\n"
        if hit["figures"] is not None:
            yield _figures_line(hit["figures"], hit["figures_next"])
    if payload["without_sidecar"]:
        # Absent from the passage index, so without this the result reads
        # as "the corpus has nothing on that".
        yield (
            f"\n  [note] {payload['without_sidecar']} parsed source(s) have no passage "
            "sidecar and cannot appear here at all. `--unit document` searches them; "
            '`[parser].backend = "docling"` plus a re-sync gives them one.\n'
        )
    if payload["results"]:
        yield _JUDGE[passage]
    yield _count_line(len(payload["results"]), payload["chars"])


def _evidence_lines(payload: RetrieveEvidencePayload) -> Iterator[str]:
    if not payload["passages"]:
        yield (
            f"{payload['citekey']}: no passage matches that query "
            "(or the corpus layer has no parsed text for it).\n"
        )
    for passage, figures in zip(payload["passages"], payload["passage_figures"], strict=True):
        yield f"\n  {passage}\n"
        yield _figures_line(figures, [])
    yield _count_line(len(payload["passages"]), payload["chars"])


def _figures_line(figures: FigureRefs, following: list[str]) -> str:
    if figures["status"] == "not_indexed":
        return "  figures: not indexed (run enrich --stages docling)\n"
    named = figures["cites"] + [f"{cite} (next paragraph)" for cite in following]
    if figures["unresolved"]:
        named.append("unresolved: " + ", ".join(figures["unresolved"]))
    return f"  figures: {'; '.join(named) if named else 'none referenced'}\n"


def _count_line(results: int, chars: int) -> str:
    return f"\n  {results} result(s), {chars:,} characters returned.\n"


def _logged_lines(payload: RetrieveSearchPayload | RetrieveEvidencePayload) -> Iterator[str]:
    if payload["logged"]:
        yield f"  Logged to {payload['logged']}\n"


def render_search(payload: RetrieveSearchPayload) -> str:
    """Stdout as `main` writes it; the notes it puts on stderr are not here."""
    cut = _Y_PREV_CUT if payload["y_prev_truncated"] else ""
    return cut + "".join(_search_lines(payload)) + "".join(_logged_lines(payload))


def render_evidence(payload: RetrieveEvidencePayload) -> str:
    return "".join(_evidence_lines(payload)) + "".join(_logged_lines(payload))


RENDERS = {"search": render_search, "evidence": render_evidence}  # pylint: disable=invalid-name
