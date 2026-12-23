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


def _held(path):
    with open(path, "a", encoding="utf-8") as found:
        found.write(f"{os.getpid()}\n")
    while True:
        time.sleep(1)


def _wait_for(path):
    while not Path(path).exists():
        time.sleep(0.02)


def _pool(spec):
    executor = ProcessPoolExecutor(max_workers=spec["workers"])
    futures = [executor.submit(_held, spec["pids"]) for _ in range(spec["workers"])]
    pids = Path(spec["pids"])
    while not pids.exists() or len(pids.read_text(encoding="utf-8").split()) < spec["workers"]:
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
    subprocess.Popen([sys.executable, "-c", f"import time; time.sleep({seconds})"])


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
