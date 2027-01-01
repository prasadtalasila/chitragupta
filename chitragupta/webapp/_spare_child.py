"""One worker process: how it is started, asked and read back."""

import contextlib
import importlib
import subprocess
import sys
from typing import Any

from chitragupta.webapp._spare_worker import framed, read_frame

# By -c, not -m: no submodule carries a __main__ block (docs/ARCHITECTURE.md).
WORKER = "import sys; from chitragupta.webapp._spare_worker import main; main(sys.argv[1:])"


def rebuilt(module: str, name: str, args: tuple, state: dict[str, Any]) -> BaseException:
    kind = importlib.import_module(module)
    for part in name.split("."):
        kind = getattr(kind, part)
    exc = kind.__new__(kind, *args)
    exc.args = args
    exc.__dict__.update(state)
    return exc


def asked_of(child: subprocess.Popen, request: tuple[str, str, dict[str, Any]]) -> Any | None:
    # Stdin stays open until the answer is read: a child whose input ends first knows its server is
    # gone, and ends itself.
    try:
        child.stdin.write(framed(request))  # type: ignore[union-attr]
        child.stdin.flush()  # type: ignore[union-attr]
        return read_frame(child.stdout)  # type: ignore[arg-type]
    except (OSError, ValueError):
        return None
    finally:
        with contextlib.suppress(OSError):
            child.stdin.close()  # type: ignore[union-attr]
        child.stdout.close()  # type: ignore[union-attr]
        child.wait()


def start(warm: tuple[str, ...], env: dict[str, str]) -> subprocess.Popen:
    # -P: the working directory never shadows the package the server runs.
    return subprocess.Popen(
        [sys.executable, "-P", "-c", WORKER, *warm],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=env,
    )
