"""`review feedback`: an agent's comments on one section, checked and printed."""

import argparse

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.review._feedback_checks import FeedbackComment
from chitragupta.core.review.feedback import (
    MAX_COMMENTS,
    MAX_TEXT,
    FeedbackPayload,
    build_feedback,
)

BUILD = build_feedback  # pylint: disable=invalid-name

EPILOG = f"""\
Examples:
$ python -m chitragupta.review feedback content/drafts/<topic>/<stem>.md
$ python -m chitragupta.review feedback content/drafts/<topic>/<stem>.md --json
$ python -m chitragupta.review feedback content/drafts/<topic>/<stem>.md --ground --json

First write feedback.json in the draft's dossier. It is deleted once read:
{{"section": "<heading's title, or null for the text above the first section>",
 "line": <the heading's line; needed only when two headings share the title>,
 "comments": [{{"kind": "question", "quote": "...", "text": "..."}}]}}

kind: question, note or rewrite. quote: words copied from the draft, in one
paragraph, long enough to appear once. text: the comment, or for a rewrite the
words to put in the quote's place, citing only what the section already cites,
or with --ground also a paper of the draft's evidence.md.
At most {MAX_COMMENTS} comments of {MAX_TEXT} characters.
"""


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(description="An agent's comments on one section, checked.")
    parser.epilog = EPILOG
    parser.add_argument("draft", help="Path to the draft")
    parser.add_argument(
        "--ground",
        action="store_true",
        help="Let a rewrite also cite the papers in the draft's kept evidence",
    )
    parser.add_argument(
        "--json", action="store_true", help="Print the comments as JSON, as the webapp reads them"
    )
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _run.run(
        "review feedback",
        lambda: build_feedback(args.draft, ground=args.ground),
        render_text,
        as_json=args.json,
    )


def _comment(number: int, comment: FeedbackComment) -> str:
    lines = [
        f"{number}. line {comment['line']}  {comment['kind']}",
        f"   “{' '.join(comment['quote'].split())}”",
        f"   {'→ ' if comment['kind'] == 'rewrite' else ''}{comment['text']}",
    ]
    return "\n".join([*lines, *(f"   ! {warning}" for warning in comment["warnings"])])


def render_text(payload: FeedbackPayload) -> str:
    where = payload["section"] or "the text above the first section"
    count = len(payload["comments"])
    many = f"{count} comment{'' if count == 1 else 's'}"
    parts = [f"Feedback on {where}, {payload['draft']}: {many}"]
    parts += [_comment(n, comment) for n, comment in enumerate(payload["comments"], 1)]
    if payload["dropped"]:
        parts.append("\n".join(payload["dropped"]))
    return "\n\n".join(parts) + "\n"
