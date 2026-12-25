import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import chitragupta
from chitragupta.cli._run import run_lines
from chitragupta.core import config, events, results, runlock
from chitragupta.core.corpus.pdf_text._interrupt import interrupt_guard
from chitragupta.core.invocation import Invocation, Option

INVOCATION = Invocation("fake pipeline", Option("script", "--script"))


def _held(folder):
    (Path(folder) / str(os.getpid())).touch()
    while True:
        time.sleep(1)


def _wait_for(path):
    while not Path(path).exists():
        time.sleep(0.02)


def _pool(spec):
    pids = Path(spec["pids"])
    pids.mkdir()
    executor = ProcessPoolExecutor(max_workers=spec["workers"])
    futures = [executor.submit(_held, spec["pids"]) for _ in range(spec["workers"])]
    while len(list(pids.iterdir())) < spec["workers"]:
        time.sleep(0.02)
    with interrupt_guard(executor, lambda: "fake pool"):
        events.emit({"kind": "notice", "channel": "report", "text": "pool running"})
        for future in as_completed(futures):
            future.result()


def _facts(_value):
    facts = {
        "file": chitragupta.__file__,
        "safe_path": sys.flags.safe_path,
        "root": str(config.PROJECT_ROOT),
        "cwd": os.getcwd(),
    }
    events.emit({"kind": "notice", "channel": "report", "text": json.dumps(facts)})


def _orphan(seconds):
    code = f"import time; time.sleep({seconds})"
    subprocess.Popen([sys.executable, "-c", code], start_new_session=True)


STRAY = (
    "import os, signal, sys, time; "
    "[signal.signal(getattr(signal, s), signal.SIG_IGN) "
    "for s in ('SIGINT', 'SIGTERM', 'SIGBREAK') if hasattr(signal, s)]; "
    "open(os.path.join(sys.argv[1], str(os.getpid())), 'w').close(); time.sleep(120)"
)


def _stray(folder):
    Path(folder).mkdir()
    subprocess.Popen([sys.executable, "-c", STRAY, folder])
    while not any(Path(folder).iterdir()):
        time.sleep(0.02)


def _spin(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(0.05)


def _ignore(names):
    for name in names:
        signal.signal(getattr(signal, name), signal.SIG_IGN)


ACTIONS = {
    "emit": events.emit,
    "raw": lambda text: (sys.stdout.write(text), sys.stdout.flush()),
    "stderr": lambda text: (sys.stderr.write(text), sys.stderr.flush()),
    "wait": _wait_for,
    "sleep": time.sleep,
    "spin": _spin,
    "pool": _pool,
    "ignore": _ignore,
    "facts": _facts,
    "orphan": _orphan,
    "stray": _stray,
    "exit": os._exit,
}


def _step(step):
    (action, value), *_ = step.items()
    if action == "raise":
        raise RuntimeError(value)
    if action == "interrupt":
        raise KeyboardInterrupt
    ACTIONS[action](value)


@results.command(INVOCATION)
def build(*, script, on_event=events.ignore, configure_logging=False):
    del configure_logging
    asked = json.loads(Path(script).read_text(encoding="utf-8"))
    lock = runlock.pipeline_lock() if asked["lock"] else contextlib.nullcontext()
    with events.sink(on_event), lock:
        for step in asked["steps"]:
            _step(step)
    return {"pid": os.getpid(), "lock": str(config.PIPELINE_LOCK_PATH)}


if __name__ == "__main__":
    options = {"script": sys.argv[1], "configure_logging": False}
    sys.exit(run_lines(build, options, {runlock.AlreadyRunning: ("  ", "stderr")}))
