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
# What only a serve reads; `--json` serves nothing, so it refuses them.
SERVE_ONLY = {
    "--port": lambda args: args.port != 0,
    "--no-browser": lambda args: args.no_browser,
    "--agent": lambda args: args.agent is not None,
    "--setup": lambda args: args.setup,
}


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
        help="The agent harness the webapp runs: claude (Claude Code), codex (Codex "
        "0.173.0 or later) or opencode (OpenCode 1.19.6 or later, with ripgrep). "
        "Without it, the one this project is set up for.",
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Serve only the setup page, which edits config.toml. It stops after you save.",
    )
    parser.add_argument(
        "--reconfigure",
        action="store_true",
        help="With --setup, change a project that has already been set up.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the paths of this project's private runtime folder and its files "
        "as JSON, and exit without serving.",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    return (_paths if args.json else _serve)(parser, args)


def _setup(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.agent is not None:
        parser.error("--setup runs no agent; drop --agent")
    from chitragupta.webapp.setup import serve

    return serve.serve(
        port=args.port, open_browser=not args.no_browser, reconfigure=args.reconfigure
    )


def _serve(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.setup:
        return _setup(parser, args)
    if args.reconfigure:
        parser.error("--reconfigure goes with --setup")
    from chitragupta.webapp import serve

    from chitragupta.cli._run import notices

    with notices():
        return serve.serve(
            port=args.port,
            open_browser=not args.no_browser,
            agent=args.agent,
        )


def _paths(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    serving = [flag for flag, given in SERVE_ONLY.items() if given(args)]
    if serving:
        parser.error(f"--json prints the runtime paths and serves nothing; drop {serving[0]}")
    from chitragupta.cli._run import print_document, print_refusal
    from chitragupta.core import config, webapp_runtime
    from chitragupta.core.refusals import Refusal

    try:
        payload = webapp_runtime.paths(config.discover_project_root())
    except Refusal as exc:
        return print_refusal(exc, {}, as_json=True)
    print_document(payload)
    return 0
