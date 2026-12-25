"""The console scripts' `main`. Imports only `sys`, and prints for itself: after a Ctrl-C while the
package loads, a half-loaded module would fail any import the message needed.
"""

import sys

# What a shell reports for a program ended by SIGINT.
EXIT_INTERRUPTED = 130
INTERRUPTED = (
    "Interrupted: the command stopped before it finished. Run it again when you are ready."
)


def interrupted() -> int:
    print(f"\n{INTERRUPTED}", file=sys.stderr)
    return EXIT_INTERRUPTED


def main(argv=None) -> int:
    try:
        from chitragupta.cli.main import main as run

        return run(argv)
    except KeyboardInterrupt:
        return interrupted()
