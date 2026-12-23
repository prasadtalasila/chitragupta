"""The package's single front door: `chitragupta <layer> <verb> ...` (docs/ARCHITECTURE.md states
the command-depth invariant). Parses only the layer name and forwards the rest verbatim, so a
layer's flags cannot drift.

`python -m chitragupta.<layer>` must keep working: hooks and skills invoke it, because a hook
launcher missing from PATH fails silently.
"""

import argparse
import importlib
import sys

from chitragupta.cli.command_help import HELP, verbs
from chitragupta.cli.help_format import dispatcher_parser
from chitragupta.core.progname import prog_for
from chitragupta.core.version import installed_version

# Imported lazily by name: `draft gate` must run on a bare interpreter and never pay for `enrich`'s
# optional imports.
LAYERS = {
    name: (module, HELP[name][0])
    for name, module in {
        "corpus": "chitragupta.cli.corpus",
        "draft": "chitragupta.cli.draft",
        "review": "chitragupta.cli.review",
        "enrich": "chitragupta.cli.enrich",
    }.items()
}

COMMANDS = {
    name: (module, HELP[name][0])
    for name, module in {
        "init": "chitragupta.cli.init",
        "doctor": "chitragupta.cli.doctor",
        "install": "chitragupta.cli.install",
        "figure": "chitragupta.cli.figure",
        "webapp": "chitragupta.cli.webapp",
    }.items()
}

CHOICES = {**LAYERS, **COMMANDS}

DESCRIPTION = (
    "Turn a curated bibliography into grounded drafts, "
    "with every citekey verified against a real parse."
)


def tree_rows() -> list[tuple[str, str]]:
    """Read from command_help.py, so help imports no layer."""
    rows = []
    for name, (one_line, _) in HELP.items():
        rows.append((name, one_line))
        rows.extend((f"  {verb}", text) for verb, text in verbs(name).items())
    return rows


def build_parser() -> argparse.ArgumentParser:
    prog = prog_for("")
    parser = dispatcher_parser(
        prog,
        DESCRIPTION,
        tree_rows(),
        "layer",
        choices=sorted(CHOICES),
        hint=f"Run '{prog} COMMAND --help' for a command's commands and flags.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=installed_version(),
        help="Show the version and exit.",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.layer is None:
        parser.print_help()
        return 0
    # Past the parse: `--help` loads only what tests/cli/test_help_imports.py lists.
    from chitragupta.cli.entry import guarded

    return guarded(args.layer, args.rest, lambda: _run_layer(args.layer, args.rest))


def _run_layer(layer: str, rest: list[str]) -> int:
    from chitragupta.cli._run import notices

    module = importlib.import_module(CHOICES[layer][0])
    with notices():
        # `enrich` reads sys.argv itself; restored afterwards so a second main() call does not
        # inherit it.
        if layer == "enrich":
            saved, sys.argv = sys.argv, [prog_for("enrich"), *rest]
            try:
                return module.main()
            finally:
                sys.argv = saved
        return module.main(rest)
