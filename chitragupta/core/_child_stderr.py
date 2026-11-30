"""The one place the core writes a standard stream: a worker process's
stderr, which no sink in the parent can reach (plans/1280, F Q6).

`sys.stderr` is read per call, so a parse's `pdf_text` annotation (the
citekey prefix) still wraps the line.
"""

import sys


def warn(line: str) -> None:
    sys.stderr.write(f"{line}\n")
