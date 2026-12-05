import contextlib
import dataclasses
import functools
import inspect
import io
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from _parity_cases import DIFFERENCES, Case
from _parity_project import run_cli

from chitragupta.cli import main as front
from chitragupta.core import results, verdicts
from chitragupta.core.policy import rows, scope
from chitragupta.webapp import _executor
from chitragupta.webapp._app import build_app
from tests.document_schemas import mismatch
from tests.webapp.conftest import AUTH, PORT, TOKEN, idle_sessions, make_app_dir

BASE = f"http://127.0.0.1:{PORT}"

CORE_THREAD = f"{_executor.THREAD_NAME}_0"
CLI_WORKERS = 8
WAIT = 30
CLI_SCOPES = {"unrestricted": None, "read": scope.READ}


@dataclass
class Call:
    verb: str
    thread: str
    scope: scope.Scope
    arguments: dict[str, Any]
    raw: tuple
    result: Any = None


@dataclass
class Recorder:
    calls: list[Call] = field(default_factory=list)
    active: int = 0
    most: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)
    held: tuple[threading.Event, threading.Event] | None = None

    def taken(self) -> list[Call]:
        found, self.calls = self.calls, []
        return found


def _recording(recorder: Recorder, verb: str, built):
    signature = inspect.signature(built)

    @functools.wraps(built)
    def recorded(*args, write_scope=None, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        with scope.override(write_scope) if write_scope else contextlib.nullcontext():
            seen = scope.load()
        raw = (args, {**kwargs, "write_scope": write_scope})
        call = Call(verb, threading.current_thread().name, seen, dict(bound.arguments), raw)
        with recorder.lock:
            recorder.calls.append(call)
            recorder.active += 1
            recorder.most = max(recorder.most, recorder.active)
            held, recorder.held = recorder.held, None
        if held is not None:
            started, release = held
            started.set()
            assert release.wait(WAIT)
        try:
            call.result = built(*args, write_scope=write_scope, **kwargs)
        finally:
            with recorder.lock:
                recorder.active -= 1
        return call.result

    return recorded


def webapp_modules():
    return [
        module
        for name, module in sorted(sys.modules.items())
        if name.startswith("chitragupta.webapp")
    ]


def _routes_with(value, built, wrapped):
    if not isinstance(value, tuple) or all(getattr(i, "builder", None) is not built for i in value):
        return None
    return tuple(
        dataclasses.replace(item, builder=wrapped)
        if getattr(item, "builder", None) is built
        else item
        for item in value
    )


def record(monkeypatch) -> Recorder:
    recorder = Recorder()
    for verb, registered in results.REGISTRY.items():
        for built in registered:
            wrapped = _recording(recorder, verb, built)
            for module in webapp_modules():
                for name, value in vars(module).copy().items():
                    swapped = _routes_with(value, built, wrapped)
                    if value is built or swapped is not None:
                        monkeypatch.setattr(module, name, wrapped if value is built else swapped)
    return recorder


def cli(case: Case) -> tuple[int, dict]:
    out = io.StringIO()
    chosen = CLI_SCOPES[case.scope]
    overridden = scope.override(chosen) if chosen else contextlib.nullcontext()
    stdin = io.StringIO(case.stdin or "")
    with overridden, contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            sys.stdin, held = stdin, sys.stdin
            code = front.main([*case.argv, "--json"])
        except SystemExit as exc:
            code = exc.code
        finally:
            sys.stdin = held
    return code, json.loads(out.getvalue())


def request(client, case: Case):
    if case.method == "GET":
        return client.get(case.path, params=dict(case.request), headers=AUTH)
    return client.post(case.path, json=dict(case.request), headers={**AUTH, "Origin": BASE})


def _without(document: dict, case: Case) -> dict:
    hidden = DIFFERENCES.get(case.differs, frozenset()) if case.differs else frozenset()
    return {key: value for key, value in document.items() if key not in hidden}


def proven(case: Case, calls: list[Call], route_scope: scope.Scope = scope.READ) -> Call:
    assert calls, f"{case.label}: the route called no registered builder"
    for call in calls:
        assert call.thread == CORE_THREAD, (case.label, call.thread)
        assert call.scope == route_scope, (case.label, call.scope)
    (call,) = calls
    selected = [row.number for row in rows.matching(call.verb, call.arguments)]
    modes = [number for number in selected if not rows.ROWS[number - 1].base]
    expected = [case.row] if not rows.ROWS[case.row - 1].base else []
    assert case.row in selected and modes == expected, (
        f"{case.label}: the route's call selects rows {selected}, not row {case.row}"
    )
    return call


def agree(case: Case, status: int, body: dict, cli_side: tuple[int, dict]) -> dict:
    code, document = cli_side
    assert _without(body, case) == _without(document, case), case.label
    if status == 200:
        assert code in (0, 1), case.label
    else:
        assert code == body["refusal"]["exit_code"], case.label
        assert mismatch(body, "refusal") is None, case.label
    return document


def compare(
    case: Case,
    status: int,
    body: dict,
    cli_side: tuple[int, dict],
    calls: list[Call],
    route_scope: scope.Scope = scope.READ,
):
    document = agree(case, status, body, cli_side)
    call = proven(case, calls, route_scope)
    if status == 200:
        assert cli_side[0] == verdicts.exit_code(call.verb, call.result), case.label
        assert mismatch(body, case.shape or call.verb) is None, case.label
    return document


def fresh_cli(root: Path, case: Case) -> tuple[int, dict]:
    extra = {}
    if case.scope == "read":
        scope_file = root.parent / "read.scope"
        scope_file.write_text("read\n", encoding="utf-8")
        extra[scope.VARIABLE] = str(scope_file)
    done = run_cli(root, *case.argv, "--json", **extra)
    return done.returncode, json.loads(done.stdout)


def fresh_clis(root: Path, cases) -> list[tuple[int, dict]]:
    with ThreadPoolExecutor(max_workers=CLI_WORKERS) as pool:
        return list(pool.map(functools.partial(fresh_cli, root), cases))


def run(client, recorder: Recorder, case: Case) -> dict:
    recorder.taken()
    response = request(client, case)
    calls = recorder.taken()
    return compare(case, response.status_code, response.json(), cli(case), calls)


def app_for(base):
    return build_app(
        port=PORT,
        token=TOKEN,
        static_dir=make_app_dir(base / "app"),
        sessions=idle_sessions(base),
    )
