"""Imports `chitragupta.webapp` only inside `main`, so parsing never loads it."""

import argparse
import sys

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.progname import prog_for_command

DESCRIPTION = (
    "Serve the webapp on 127.0.0.1 only. The URL it prints carries "
    "a one-run token; open it in your browser. There is no way to bind another "
    "address: from another machine, use an SSH tunnel (ssh -L PORT:127.0.0.1:PORT HOST)."
)
# The same three as `webapp/agent/harness.py`'s NAMES; a test pins each.
AGENTS = ("claude", "codex", "opencode")


def port_arg(value: str) -> int:
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a port number: {value!r}") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"port must be 1-65535, got {port}")
    return port


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=prog_for_command("webapp"), description=DESCRIPTION)
    parser.add_argument(
        "--port",
        type=port_arg,
        default=0,
        help="Serve on this port (1-65535). Without it the OS picks a free one.",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Print the URL and do not open a browser.",
    )
    parser.add_argument(
        "--agent",
        choices=AGENTS,
        help="The agent harness the webapp runs: claude (Claude Code) or codex (Codex "
        "0.173.0 or later); opencode is not available yet. Without it, the one this "
        "project is set up for; with more than one, it asks on a terminal.",
    )
    return parser


def ask_agent(names) -> str | None:
    question = f"This project is set up for {', '.join(names)}. Which agent should the webapp run?"
    while True:
        try:
            answer = input(f"{question} [{'/'.join(names)}] ").strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if answer in names:
            return answer


def main(argv=None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    from chitragupta.webapp import serve

    from chitragupta.cli._run import notices

    with notices():
        return serve.serve(
            port=args.port,
            open_browser=not args.no_browser,
            agent=args.agent,
            ask=ask_agent if sys.stdin.isatty() else None,
        )
