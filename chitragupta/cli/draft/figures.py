"""`draft figures`: what one synced paper's figures are, as a reading aid."""

import argparse
import json
import sys
from collections.abc import Iterator

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.draft_figures import FigureIndexError, FiguresPayload, build_figures
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, Refusal, UsageRefused

BUILD = build_figures  # pylint: disable=invalid-name

# Nothing on stdout: `--json` must not get a half-trusted list.
REFUSALS = {
    NotFound: ("[error] ", "stderr"),
    FigureIndexError: ("[error] ", "stderr"),
    UsageRefused: ("[error] ", "stderr"),
    DossierError: ("[error] ", "stderr"),
}

DESCRIPTION = (
    "The figures of one synced paper: caption, page, the string to cite each by, "
    "and the crop to look at. A reading aid: a draft never reproduces a source "
    "figure, except a verbatim digest, which may place the crop beside the run "
    "it belongs to (docs/VERBATIM-DIGEST.md)."
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=f"{prog_for('draft')} figures", description=DESCRIPTION)
    parser.add_argument("citekey", nargs="?")
    parser.add_argument("--draft", help="With --section: the draft whose kept evidence to read")
    parser.add_argument(
        "--section", help="With --draft: the figures this section's kept evidence names"
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: "list[str] | None" = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import dispatched, print_dispatched, print_refusal

    try:
        payload = build_figures(args.citekey, draft=args.draft, section=args.section)
    except (NotFound, FigureIndexError, UsageRefused, DossierError) as exc:
        return print_refusal(exc, REFUSALS, as_json=args.json)
    except Refusal as exc:
        if not dispatched(exc, args.json, "draft"):
            raise
        return print_dispatched(exc, as_json=args.json)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        # Written as it renders, so a record the text cannot show leaves
        # the lines before it on stdout, as it did when they were printed.
        sys.stdout.writelines(_chunks(payload))
    # Zero either way: "not enriched" and "no figures" are true answers;
    # read-only lookups never fail a caller for what the corpus contains.
    return 0


def render_text(payload: FiguresPayload) -> str:
    return "".join(_chunks(payload))


def _chunks(payload: FiguresPayload) -> Iterator[str]:
    """One block per figure, the citation string first: it belongs in a
    draft, the image path does not."""
    if payload.get("section") is not None:
        yield from _section_chunks(payload)
        return
    citekey, records = payload["citekey"], payload["figures"]
    if payload["reason"]:
        yield f"{payload['reason']}\n"
        return
    if not records:
        yield f"{citekey}: no figures recorded in its docling parse.\n"
        return
    yield f"{citekey}: {len(records)} figure(s).\n"
    for record in records:
        yield f"\n  {record['cite']}\n"
        if record.get("caption"):
            yield f"    caption: {record['caption']}\n"
        if record.get("image_path"):
            yield f"    image:   {record['image_path']}\n"


def _section_chunks(payload: FiguresPayload) -> Iterator[str]:
    section, records = payload["section"], payload["figures"]
    if not records and not payload["unmatched"]:
        yield f"{section}: no figure named in kept evidence.\n"
        return
    yield f"{section}: {len(records)} figure(s) from kept evidence.\n"
    for record in records:
        yield f"\n  {record['cite']}\n"
        if record.get("caption"):
            yield f"    caption: {record['caption']}\n"
        if record.get("image_path"):
            yield f"    image:   {record['image_path']}\n"
    if payload["unmatched"]:
        yield "\n"
        for cite in payload["unmatched"]:
            yield f"  unmatched: {cite}\n"
