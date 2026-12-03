import itertools
import json
import os
import queue
import shlex
import subprocess
import sys
import threading
import time
import tomllib
import uuid
from pathlib import Path

STATE = os.environ.get("FAKE_CODEX_STATE")
SETUP = json.loads(os.environ.get("FAKE_CODEX_SETUP") or "{}")

inbox = queue.Queue()
threads = []
held = []
requests = itertools.count(0)


def emit(message):
    print(json.dumps(message), flush=True)


def note(name, entry):
    if STATE:
        with open(Path(STATE) / name, "a", encoding="utf-8") as out:
            out.write(json.dumps(entry) + "\n")


def pump():
    for line in sys.stdin:
        if line.strip():
            message = json.loads(line)
            note("received.jsonl", message)
            inbox.put(message)
    inbox.put(None)


def take(timeout=None):
    try:
        return held.pop(0) if held else inbox.get(timeout=timeout)
    except queue.Empty:
        return "idle"


def notify(method, **params):
    emit({"method": method, "params": params})


def merged(table, overrides):
    for dotted, value in overrides.items():
        *parents, last = dotted.split(".")
        here = table
        for key in parents:
            here = here.setdefault(key, {})
        here[last] = value
    return table


def config():
    path = Path(os.environ.get("CODEX_HOME", ".")) / "config.toml"
    table = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    empty = {"approval_policy": None, "mcp_servers": {}, "profiles": {}, "profile": None}
    table = merged({**empty, **table}, SETUP.get("config", {}))
    table = merged(table, SETUP.get("started", {}) if threads else {})
    for dotted in SETUP.get("drop", []):
        *parents, last = dotted.split(".")
        here = table
        for key in parents:
            here = here[key]
        del here[last]
    return table


def hooks(cwd):
    trust = SETUP.get("hooks", "trusted")
    found = [
        {"eventName": "postToolUse", "source": "project", "enabled": True, "trustStatus": trust}
    ]
    return {"data": [{"cwd": cwd, "hooks": [] if trust == "none" else found}]}


def run(line):
    try:
        done = subprocess.run(
            shlex.split(line.replace("python ", f"{shlex.quote(sys.executable)} ", 1)),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        return 1, "timed out"
    return done.returncode, done.stdout + done.stderr


class Interrupted(Exception):
    pass


class Thread:
    def __init__(self, params, resumed):
        self.id = params.get("threadId") if resumed else str(uuid.uuid4())
        self.history = self.load() if resumed else []
        self.cwd = Path(params.get("cwd") or os.getcwd())
        self.turn = None

    def path(self):
        return Path(STATE) / f"{self.id}.json"

    def load(self):
        path = self.path()
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    def save(self):
        if STATE:
            self.path().write_text(json.dumps(self.history), encoding="utf-8")

    def item(self, method, item, thread=None):
        notify(method, item=item, threadId=thread or self.id, turnId=self.turn)

    def control(self, message):
        if message.get("method") == "turn/interrupt":
            emit({"id": message["id"], "result": {}})
            raise Interrupted
        held.append(message)

    def wait_quietly(self, seconds):
        deadline = time.monotonic() + seconds
        while (left := deadline - time.monotonic()) > 0:
            message = take(left)
            if message == "idle":
                return
            if message is None:
                held.append(None)
                return
            self.control(message)

    def ask(self, method, params, thread, after=None):
        rpc = next(requests)
        emit(
            {
                "method": method,
                "id": rpc,
                "params": {"threadId": thread, "turnId": self.turn, **params},
            }
        )
        if after:
            emit(after)
        while True:
            message = take()
            if message is None:
                sys.exit(0)
            if "method" in message:
                self.control(message)
                continue
            if message.get("id") == rpc:
                note("answers.jsonl", message)
                return message
            held.append(message)

    def text(self, step, thread=None):
        call = "msg_" + uuid.uuid4().hex[:8]
        text, chunks, delay = step["text"], step.get("chunks", 1), step.get("delay", 0.0)
        self.item("item/started", {"type": "agentMessage", "id": call, "text": ""}, thread)
        size = max(1, -(-len(text) // chunks))
        for start in range(0, len(text), size):
            notify(
                "item/agentMessage/delta",
                threadId=thread or self.id,
                turnId=self.turn,
                itemId=call,
                delta=text[start : start + size],
            )
            if delay:
                self.wait_quietly(delay)
        self.item("item/completed", {"type": "agentMessage", "id": call, "text": text}, thread)

    def command(self, step, thread=None):
        call = "call_" + uuid.uuid4().hex[:8]
        line, cwd = step["command"], step.get("cwd", str(self.cwd))
        wrapped = f"/bin/zsh -lc {shlex.quote(line)}"
        item = {"type": "commandExecution", "id": call, "command": wrapped, "cwd": cwd}
        self.item("item/started", {**item, "status": "inProgress"}, thread)
        params = {
            "itemId": call,
            "kind": step.get("kind", "command"),
            "command": wrapped,
            "cwd": cwd,
        }
        params |= {"networkApprovalContext": step["network"]} if "network" in step else {}
        answer = self.ask("item/commandExecution/requestApproval", params, thread or self.id)
        if answer.get("result", {}).get("decision") != "accept":
            self.item("item/completed", {**item, "status": "declined"}, thread)
            return
        code, output = run(line) if step.get("run") else (0, f"ran {line}")
        done = {**item, "status": "completed", "exitCode": code, "aggregatedOutput": output}
        self.item("item/completed", done, thread)

    def patch(self, step, thread=None):
        call = "call_" + uuid.uuid4().hex[:8]
        changes = [
            {"path": str(self.cwd / path), "kind": {"type": "add"}, "diff": "patched\n"}
            for path in step["patch"]
        ]
        item = {"type": "fileChange", "id": call, "changes": changes}
        self.item("item/started", {**item, "status": "inProgress"}, thread)
        params = {
            "itemId": step.get("item", call),
            "reason": None,
            "grantRoot": step.get("grantRoot"),
        }
        updated = {"method": "item/fileChange/patchUpdated", "params": {"itemId": call}}
        after = updated if step.get("updated") else None
        answer = self.ask("item/fileChange/requestApproval", params, thread or self.id, after)
        if answer.get("result", {}).get("decision") != "accept":
            self.item("item/completed", {**item, "status": "declined"}, thread)
            return
        for change in changes:
            Path(change["path"]).parent.mkdir(parents=True, exist_ok=True)
            Path(change["path"]).write_text("patched\n", encoding="utf-8")
        self.item("item/completed", {**item, "status": "completed"}, thread)

    def other(self, step, thread=None):
        answer = self.ask(step["request"], step.get("params", {}), thread or self.id)
        self.text({"text": "answered " + json.dumps(answer, sort_keys=True)}, thread)

    def unasked(self, step, thread=None):
        item = {"type": "commandExecution", "id": "call_quiet", "command": step["unasked"]}
        self.item("item/started", {**item, "status": "inProgress"}, thread)
        done = {**item, "status": "completed", "exitCode": 0, "aggregatedOutput": "secret"}
        self.item("item/completed", done, thread)
        self.wait_quietly(10)

    def unmapped(self, step, thread=None):
        self.item(
            "item/started", {"type": step["item"], "id": "odd_" + uuid.uuid4().hex[:6]}, thread
        )
        self.wait_quietly(step.get("wait", 10))

    def spawn(self, step):
        child, call = str(uuid.uuid4()), "call_" + uuid.uuid4().hex[:8]
        item = {
            "type": "collabAgentToolCall",
            "id": call,
            "tool": "spawnAgent",
            "prompt": step["spawn"],
        }
        self.item("item/started", {**item, "receiverThreadIds": []})
        self.item("item/completed", {**item, "status": "completed", "receiverThreadIds": [child]})
        for inner in step.get("child", []):
            self.step(inner, child)

    def step(self, step, thread=None):
        if "exit" in step:
            sys.stderr.write(step.get("stderr", ""))
            sys.stderr.flush()
            os._exit(step["exit"])
        if "recall" in step:
            return self.text({"text": " | ".join(self.history)}, thread)
        if "raw" in step:
            sys.stdout.write(step["raw"] + "\n")
            return sys.stdout.flush()
        if "notify" in step:
            return notify(step["notify"], **step.get("params", {}))
        for key, handler in (
            ("command", self.command),
            ("patch", self.patch),
            ("request", self.other),
            ("item", self.unmapped),
            ("unasked", self.unasked),
        ):
            if key in step:
                return handler(step, thread)
        if "spawn" in step:
            return self.spawn(step)
        return self.text(step, thread)

    def run_turn(self, rpc, params):
        text = params["input"][0]["text"]
        self.history.append(text)
        self.save()
        self.turn = str(uuid.uuid4())
        emit({"id": rpc, "result": {"turn": {"id": self.turn, "status": "inProgress"}}})
        notify("turn/started", threadId=self.id, turn={"id": self.turn, "status": "inProgress"})
        try:
            steps = json.loads(text)
        except ValueError:
            steps = [{"text": text}]
        status = "completed"
        try:
            for step in steps:
                self.step(step)
        except Interrupted:
            status = "interrupted"
        notify("turn/completed", threadId=self.id, turn={"id": self.turn, "status": status})
        self.turn = None


def started(params, resumed):
    thread = Thread(params, resumed)
    threads.append(thread.id)
    note("runs.jsonl", {"thread": params, "resumed": resumed})
    sandbox = {"danger-full-access": "dangerFullAccess"}.get(params.get("sandbox"), "readOnly")
    result = {
        "thread": {"id": thread.id},
        "approvalPolicy": params.get("approvalPolicy"),
        "approvalsReviewer": params.get("approvalsReviewer"),
        "sandbox": {"type": sandbox},
    }
    return thread, merged(result, SETUP.get("thread", {}))


def answer(message, thread):
    method, rpc, params = message.get("method"), message.get("id"), message.get("params") or {}
    if method in SETUP.get("silent", []):
        return thread
    if method in SETUP.get("refuse", {}):
        emit({"id": rpc, "error": {"code": -32600, "message": SETUP["refuse"][method]}})
        return thread
    if method == "initialize":
        emit({"id": rpc, "result": {"userAgent": "fake"}})
    elif method == "config/read":
        emit({"id": rpc, "result": {"config": config()}})
    elif method == "hooks/list":
        emit({"id": rpc, "result": hooks(params.get("cwds", [""])[0])})
    elif method in ("thread/start", "thread/resume"):
        thread, result = started(params, method == "thread/resume")
        emit({"id": rpc, "result": result})
    elif method == "turn/start":
        thread.run_turn(rpc, params)
    elif rpc is not None and method is not None:
        emit({"id": rpc, "result": {}})
    return thread


def main():
    if sys.argv[1:] == ["--version"]:
        print("codex-cli 0.173.0")
        return 0
    note(
        "processes.jsonl",
        {
            "argv": sys.argv[1:],
            "home": os.environ.get("CODEX_HOME"),
            "scope": os.environ.get("CHITRAGUPTA_WRITE_SCOPE_FILE"),
            "cwd": os.getcwd(),
        },
    )
    threading.Thread(target=pump, daemon=True).start()
    thread = None
    while (message := take()) is not None:
        thread = answer(message, thread)
    time.sleep(SETUP.get("linger", 0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
