"""`corpus topics`: which corpus papers each hand-authored seed topic matched."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.corpus.seed_topics import (
    SeedTopic,
    SeedTopicsError,
    TopicsPayload,
    build_topics,
)
from chitragupta.core.progname import prog_for

DESCRIPTION = "Show which corpus papers each hand-authored seed topic matched."

BUILD = build_topics  # pylint: disable=invalid-name


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=f"{prog_for('corpus')} topics", description=DESCRIPTION)
    parser.add_argument(
        "--topic",
        metavar="PHRASE",
        help="show only this seed topic's papers, instead of every topic",
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    from chitragupta.cli._run import run

    return run(
        "corpus topics",
        lambda: build_topics(topic=args.topic),
        render_text,
        as_json=args.json,
        catch=(SeedTopicsError,),
    )


def render_text(payload: TopicsPayload) -> str:
    if not payload["recorded"]:
        return (
            "No seed-topic matches recorded yet. Write "
            f"{payload['seed_topics']} and run "
            f"`{prog_for('enrich')} --stages seed-topics`.\n"
        )
    topic = payload["topic"]
    if topic is not None and not payload["topics"]:
        known = ", ".join(payload["known"]) or "none"
        return f"No seed topic named {topic!r}. Recorded topics: {known}\n"
    lines = [line for entry in payload["topics"] for line in _topic_lines(entry)]
    # Only when showing everything: a per-phrase view did not ask for
    # corpus-wide coverage.
    if topic is None:
        lines.extend(_coverage(payload))
    return "\n".join(lines).rstrip() + "\n"


def _topic_lines(topic: SeedTopic) -> list[str]:
    matches, considered = topic["matches"], topic["considered"]
    shown = (
        f"{len(matches)} of {considered} papers"
        if considered > len(matches)
        else f"{len(matches)} papers"
    )
    return [
        f"{topic['phrase']}  ({shown})",
        *(f"    {match['score']:.3f}  {match['citekey']}" for match in matches),
        "",
    ]


def _coverage(payload: TopicsPayload) -> list[str]:
    unmatched = payload["unmatched"]
    lines = [
        f"{payload['n_docs']} documents, "
        f"{len(payload['topics'])} seed topics, "
        f"{len(unmatched)} documents matched no topic."
    ]
    # The unmatched list is what tells an author what to seed next.
    if unmatched:
        lines.append("Matched no topic: " + ", ".join(unmatched))
    return lines
