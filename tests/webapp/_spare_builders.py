import os
import sys
import threading
import time
from pathlib import Path

from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.refusals import NotFound


def where(**kwargs):
    print("said on stdout")
    return {
        "pid": os.getpid(),
        "project": os.environ["CHITRAGUPTA_PROJECT"],
        "kwargs": kwargs,
        "loaded": sorted(name for name in sys.modules if name.startswith("tests.webapp._spare")),
    }


def missing(**_kwargs):
    raise NotFound("no such draft", exit_code=3)


def unparsed(**_kwargs):
    raise SpecProblems(["no title"], Path("book"))


def ended(**_kwargs):
    os._exit(3)


def lock():
    return threading.Lock()


def held(*, gate, **_kwargs):
    while not Path(gate).exists():
        time.sleep(0.02)
    return {"pid": os.getpid()}
