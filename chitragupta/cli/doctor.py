"""`chitragupta doctor`: report the toolchain's state, never install, exit 0."""

import argparse
import sys
from pathlib import Path

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.doctor import DoctorPayload, build_doctor
from chitragupta.core.progname import prog_for

BUILD = build_doctor  # pylint: disable=invalid-name

DESCRIPTION = (
    "Report the toolchain's state -- OS binaries, the enrich "
    "extra, torch vs. the GPU driver, a competing distribution, hook launchers, "
    "the webapp build."
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=prog_for("doctor"), description=DESCRIPTION)
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    from chitragupta.cli._run import run

    return run("doctor", lambda: build_doctor(Path.cwd()), render_text, as_json=args.json, catch=())


def render_text(payload: DoctorPayload) -> str:
    return "\n".join(f"[{check['tag']}] {check['message']}" for check in payload["checks"]) + "\n"
