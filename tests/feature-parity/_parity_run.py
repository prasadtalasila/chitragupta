import contextlib
import functools
import inspect
import io
import json
import sys
import threading
from dataclasses import dataclass, field
from typing import Any

from _parity_cases import DIFFERENCES, Case

from chitragupta.cli import main as front
from chitragupta.core import results, verdicts
from chitragupta.core.policy import scope
from chitragupta.webapp import _executor
from chitragupta.webapp._app import build_app
from tests.document_schemas import mismatch
from tests.webapp.conftest import AUTH, PORT, TOKEN, idle_sessions, make_app_dir

BASE = f"http://127.0.0.1:{PORT}"

CORE_THREAD = f"{_executor.THREAD_NAME}_0"
CLI_SCOPES = {"unrestricted": None, "read": scope.READ}


@dataclass
class Call:
    verb: str
    thread: str
    scope: scope.Scope
    arguments: dict[str, Any]
    result: Any = None


@dataclass
class Recorder:
    calls: list[Call] = field(default_factory=list)
    active: int = 0
    most: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)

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
        call = Call(verb, threading.current_thread().name, seen, dict(bound.arguments))
        with recorder.lock:
            recorder.calls.append(call)
            recorder.active += 1
            recorder.most = max(recorder.most, recorder.active)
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


def record(monkeypatch) -> Recorder:
    recorder = Recorder()
    for verb, registered in results.REGISTRY.items():
        for built in registered:
            wrapped = _recording(recorder, verb, built)
            for module in webapp_modules():
                for name, value in vars(module).copy().items():
                    if value is built:
                        monkeypatch.setattr(module, name, wrapped)
    return recorder


def cli(case: Case) -> tuple[int, dict]:
    out = io.StringIO()
    chosen = CLI_SCOPES[case.scope]
    overridden = scope.override(chosen) if chosen else contextlib.nullcontext()
    with overridden, contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            code = front.main([*case.argv, "--json"])
        except SystemExit as exc:
            code = exc.code
    return code, json.loads(out.getvalue())


def request(client, case: Case):
    if case.method == "GET":
        return client.get(case.path, params=dict(case.request), headers=AUTH)
    return client.post(case.path, json=dict(case.request), headers=AUTH)


def _without(document: dict, case: Case) -> dict:
    hidden = DIFFERENCES.get(case.differs, frozenset()) if case.differs else frozenset()
    return {key: value for key, value in document.items() if key not in hidden}


def proven(case: Case, calls: list[Call]) -> Call:
    assert calls, f"{case.label}: the route called no registered builder"
    for call in calls:
        assert call.thread == CORE_THREAD, (case.label, call.thread)
        assert call.scope == scope.READ, (case.label, call.scope)
    (call,) = calls
    return call


def compare(case: Case, status: int, body: dict, cli_side: tuple[int, dict], calls: list[Call]):
    code, document = cli_side
    assert _without(body, case) == _without(document, case), case.label
    call = proven(case, calls)
    if status == 200:
        assert code == verdicts.exit_code(call.verb, call.result), case.label
        assert mismatch(body, call.verb) is None, case.label
    else:
        assert code == body["refusal"]["exit_code"], case.label
        assert mismatch(body, "refusal") is None, case.label
    return document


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
