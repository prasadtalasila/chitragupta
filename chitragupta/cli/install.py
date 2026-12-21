"""`chitragupta install <stage>`: run the install-script stage a pip install cannot."""

import argparse
import shlex
import sys

from chitragupta.cli.help_format import ClickParser
from chitragupta.core import events
from chitragupta.core.install import (
    EXTRAS,
    REFUSED,
    STAGES,
    InstallPayload,
    InstallRefused,
    build_install,
)
from chitragupta.core.progname import prog_for

BUILD = build_install  # pylint: disable=invalid-name

DESCRIPTION = "Install an optional feature: OS packages, the enrich stack, or image generation."

# Shows which stages run and which refuse (#369): `choices=` alone did not.
_STAGE_HELP = (
    f"{'/'.join(sorted(s for s in STAGES if s not in REFUSED))} run a "
    f"stage; {'/'.join(sorted(REFUSED))} refuse by name and print the "
    "pip command that reaches them instead"
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=prog_for("install"), description=DESCRIPTION)
    parser.add_argument("stage", choices=sorted(STAGES), help=_STAGE_HELP)
    return parser


def _about_to_run(stage: str, command: list[str]) -> str | None:
    if stage == "os-deps":
        return f"About to run (needs root): {' '.join(command)}"
    if stage in EXTRAS:
        return f"About to run: {shlex.join(command)}"
    return None


def render_event(event: events.Event) -> None:
    """Flushed: the child shares this stdout, and on a block-buffered one
    would otherwise write ahead of the line announcing it."""
    if event.get("kind") != "install_starting":
        from chitragupta.cli._run import render_event as render_notice

        render_notice(event)
        return
    line = _about_to_run(str(event["stage"]), list(event["command"]))
    if line is not None:
        print(line, flush=True)


def main(argv=None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    from chitragupta.cli._run import run

    return run(
        "install",
        lambda: build_install(args.stage, on_event=render_event),
        render_text,
        catch=(InstallRefused,),
    )


def render_text(payload: InstallPayload) -> str:
    """The child printed everything after the plan; nothing follows it."""
    return ""
