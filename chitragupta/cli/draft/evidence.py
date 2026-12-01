"""`draft evidence`: render the evidence sidecar beside a draft."""

import argparse

from chitragupta.cli.draft.render import _format_arg
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.config import OutsideContentDir
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.evidence_appendix import EvidencePayload, PandocFailed, build_evidence
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, Refusal

BUILD = build_evidence  # pylint: disable=invalid-name

# As cli/draft/render.py: skills warn on `[error]` and carry on.
CATCH = (NotFound, OutsideContentDir, MissingBinary, PandocFailed)
REFUSALS = {MissingBinary: ("[missing-binary] ", "stderr"), Refusal: ("[error] ", "stderr")}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} evidence",
        description="Render the evidence sidecar beside a draft: each cited "
        "source and the verbatim spans its dossier marked quotable.",
    )
    parser.add_argument("input", help="Path to the draft file (Markdown or LaTeX)")
    parser.add_argument(
        "--format",
        dest="output_format",
        default="md",
        type=_format_arg,
        help="Output format (default: md)",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Write the sidecar here instead of content/rendered/<mirrored path>. "
        "Confined to content/ like every other path this writes",
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        "draft evidence",
        lambda: build_evidence(args.input, args.output_format, args.output_dir),
        render_text,
        as_json=args.json,
        refusals=REFUSALS,
        catch=CATCH,
    )


def render_text(payload: EvidencePayload) -> str:
    if payload["path"] is None:
        # Exit 0: nothing to show is expected (tutorial-writer, legacy
        # `support:` dossiers); a refusal would teach skills a workaround.
        return f"{payload['input']}: no quoted evidence recorded -- no sidecar written\n"
    return f"{payload['path']}\n"
