import atexit
import dataclasses
import os
import sys
import threading
import time
from pathlib import Path

from chitragupta.core import tex_engine
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.refusals import NotFound
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation
from chitragupta.webapp._routes._writes import DraftBody


def where(**kwargs):
    print("said on stdout")
    return {
        "pid": os.getpid(),
        "project": os.environ["CHITRAGUPTA_PROJECT"],
        "kwargs": kwargs,
        "loaded": sorted(name for name in sys.modules if name.startswith("tests.webapp._spare")),
    }


def named(draft, **_kwargs):
    return {"draft": draft}


def missing(**_kwargs):
    raise NotFound("no such draft", exit_code=3)


def read(path):
    return Path(path).read_text(encoding="utf-8")


def unparsed(**_kwargs):
    raise SpecProblems(["no title"], Path("book"))


def ended(**_kwargs):
    os._exit(3)


GRANDCHILD = (
    "import os, sys, time; part = sys.argv[1] + '.part'; "
    "open(part, 'w', encoding='utf-8').write(str(os.getpid())); os.replace(part, sys.argv[1]); time.sleep(300)"
)


def rendering(*, pidfile):
    tex_engine.run(sys.executable, ["-c", GRANDCHILD, pidfile], timeout=600)
    return {"pid": os.getpid()}


def program(**_kwargs):
    from tests.conftest import run_python

    return run_python("-c", "print('ran')").stdout.strip()


def program_reading_its_input(**_kwargs):
    from tests.conftest import run_python

    return run_python("-c", "import sys; print(repr(sys.stdin.read()))").stdout


def lock():
    return threading.Lock()


def held(*, gate, **_kwargs):
    while not Path(gate).exists():
        time.sleep(0.02)
    return {"pid": os.getpid()}


def lingering(*, gate):
    def linger():
        os.read(0, 1)
        Path(f"{gate}.eof").touch()
        held(gate=gate)

    atexit.register(linger)
    return {"pid": os.getpid()}


def drifting(**kwargs):
    gate = Path(os.environ["DRIFT_GATE"])
    while not gate.exists():
        time.sleep(0.02)
    return {"pid": os.getpid(), "all": kwargs["all_dossiers"]}


def _seen_by(draft):
    return Path(f"{draft}.pid")


def _watch(arguments):
    _seen_by(arguments["draft"]).write_text(str(os.getpid()), encoding="utf-8")
    return [Path(arguments["draft"])]


def stamped(*, draft, write_scope=None):
    Path(draft).write_text("stamped\n", encoding="utf-8")
    return {"pid": os.getpid(), "checked_in": int(_seen_by(draft).read_text(encoding="utf-8"))}


def _pondered(arguments):
    gate = os.environ.get("PONDER_GATE")
    if gate is not None:
        with open(f"{gate}.ran", "a", encoding="utf-8") as ran:
            ran.write(f"{os.getpid()}\n")
        held(gate=gate)
    return Confirmation("Stamp", f"Stamp {Path(arguments['draft']).name}.")


PONDER = "/api/test/ponder"
_ROUTES = (
    AuthoredRoute(
        "/api/test/stamp",
        1,
        DraftBody,
        stamped,
        lambda body: {"draft": body.draft},
        confirm=lambda _arguments: Confirmation("Stamp", "Stamp it."),
        watch=_watch,
        label=None,
    ),
)
ROUTES = (
    *_ROUTES,
    dataclasses.replace(_ROUTES[0], path=PONDER, slow_confirm=True, confirm=_pondered),
)
