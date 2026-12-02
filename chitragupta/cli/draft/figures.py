"""`draft figures`: what one synced paper's figures are, as a reading aid."""

import argparse
import json
import sys
from collections.abc import Iterator

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.draft_figures import FigureIndexError, FiguresPayload, build_figures
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, Refusal

BUILD = build_figures  # pylint: disable=invalid-name

# Nothing on stdout: `--json` must not get a half-trusted list.
REFUSALS = {NotFound: ("[error] ", "stderr"), FigureIndexError: ("[error] ", "stderr")}

DESCRIPTION = (
    "The figures of one synced paper: caption, page, the string to cite each by, "
    "and the crop to look at. A reading aid: a draft never reproduces a source "
    "figure, except a verbatim digest, which may place the crop beside the run "
    "it belongs to (docs/VERBATIM-DIGEST.md)."
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=f"{prog_for('draft')} figures", description=DESCRIPTION)
    parser.add_argument("citekey")
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: "list[str] | None" = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import dispatched, print_dispatched, print_refusal

    try:
        payload = build_figures(args.citekey)
    except (NotFound, FigureIndexError) as exc:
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
