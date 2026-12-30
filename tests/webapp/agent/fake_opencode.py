import base64
import itertools
import json
import os
import queue
import shlex
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATE = os.environ.get("FAKE_OPENCODE_STATE")
SETUP = json.loads(os.environ.get("FAKE_OPENCODE_SETUP") or "{}")
PASSWORD = os.environ.get("OPENCODE_SERVER_PASSWORD", "")
SCOPE = os.environ.get("CHITRAGUPTA_WRITE_SCOPE_FILE", "")
ids = itertools.count(1)
lock = threading.Lock()
subscribers = []
replies = {}
listed = {}
running = {}


def note(name, entry):
    if STATE:
        with lock, open(Path(STATE) / name, "a", encoding="utf-8") as out:
            out.write(json.dumps(entry) + "\n")


def new_id(prefix):
    return f"{prefix}_{next(ids):04d}"


def sessions_path():
    return Path(STATE) / "sessions.json"


def load_sessions():
    path = sessions_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_sessions(found):
    sessions_path().write_text(json.dumps(found), encoding="utf-8")


def publish(kind, **properties):
    event = {"id": new_id("evt"), "type": kind, "properties": properties}
    for subscriber in list(subscribers):
        subscriber.put(event)


def config():
    path = Path(os.environ.get("XDG_CONFIG_HOME", ".")) / "opencode" / "opencode.json"
    found = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    found |= {"plugin": ["file:///project/.opencode/plugins/chitragupta-gate.js"]}
    permission = found.get("permission", {}) | {"skill": {"*": "allow", "survey-writer": "deny"}}
    return found | {"permission": permission} | SETUP.get("config", {})


class Aborted(Exception):
    pass


class Turn:
    def __init__(self, session, text):
        self.session = session
        self.text = text
        self.message = new_id("msg")
        self.aborted = False

    def check(self):
        if self.aborted:
            raise Aborted

    def wait(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.check()
            time.sleep(0.02)

    def part(self, part):
        publish("message.part.updated", sessionID=self.session, part=part)

    def run(self, steps):
        running[self.session] = self
        try:
            self.steps(steps)
        finally:
            if running.get(self.session) is self:
                del running[self.session]

    def steps(self, steps):
        publish("session.status", sessionID=self.session, status={"type": "busy"})
        info = {"id": self.message, "sessionID": self.session, "role": "assistant"}
        info |= SETUP.get("ran", {})
        publish("message.updated", sessionID=self.session, info=info)
        try:
            for step in steps:
                self.check()
                self.step(step)
        except Aborted:
            error = {"name": "MessageAbortedError", "data": {"message": "Aborted"}}
            publish("session.error", sessionID=self.session, error=error)
            publish("session.idle", sessionID=self.session)
            publish("session.idle", sessionID=self.session)
            return
        publish("session.status", sessionID=self.session, status={"type": "idle"})
        publish("session.idle", sessionID=self.session)

    def step(self, step):
        for name in ("text", "whole", "recall", "tool", "unasked", "unknown", "question"):
            if name in step:
                getattr(self, "do_" + name)(step)
                return
        if "error" in step:
            error = {"name": "APIError", "data": {"message": step["error"]}}
            publish("session.error", sessionID=self.session, error=error)
        elif "exit" in step:
            os._exit(step["exit"])
        elif "end_stream" in step:
            for subscriber in list(subscribers):
                subscriber.put(None)
            self.wait(step.get("wait", 5))
        elif "raw" in step:
            for subscriber in list(subscribers):
                subscriber.put(step["raw"])
        elif "wait" in step:
            self.wait(step["wait"])

    def do_text(self, step):
        part = new_id("prt")
        base = {"id": part, "messageID": self.message, "sessionID": self.session, "type": "text"}
        self.part({**base, "text": "", "time": {"start": 1}})
        text, chunks = step["text"], step.get("chunks", 1)
        size = max(1, -(-len(text) // chunks))
        for start in range(0, len(text), size):
            delta = text[start : start + size]
            publish(
                "message.part.delta",
                sessionID=self.session,
                messageID=self.message,
                partID=part,
                field="text",
                delta=delta,
            )
            self.wait(step.get("delay", 0))
        self.part({**base, "text": text, "time": {"start": 1, "end": 2}})

    def do_whole(self, step):
        base = {"id": new_id("prt"), "messageID": self.message, "sessionID": self.session}
        self.part({**base, "type": "text", "text": step["whole"], "time": {"start": 1, "end": 2}})

    def do_recall(self, _step):
        found = load_sessions()[self.session]["history"]
        self.do_whole({"whole": "I recall: " + " | ".join(found)})

    def tool_part(self, call, tool, status, args, **extra):
        state = {"status": status, "input": args, **extra}
        part = {"id": "prt_" + call, "messageID": self.message, "sessionID": self.session}
        self.part({**part, "type": "tool", "tool": tool, "callID": call, "state": state})

    def ask(self, request, call, tool, step):
        props = {"id": request, "sessionID": self.session, "permission": step.get("as", tool)}
        props |= {"patterns": step.get("patterns", []), "metadata": {}, "always": ["*"]}
        if not step.get("no_tool"):
            props["tool"] = {"messageID": self.message, "callID": call}
        listed[request] = props
        replies[request] = (threading.Event(), {})
        publish("permission.asked", **props)

    def answered(self, request, seconds=30):
        event, body = replies[request]
        deadline = time.monotonic() + seconds
        while not event.is_set():
            self.check()
            if time.monotonic() > deadline:
                return {}
            event.wait(0.02)
        return body

    def do_tool(self, step):
        call, tool, args = new_id("call"), step["tool"], step.get("input", {})
        request = new_id("per")
        order = step.get("order", "input_first")
        self.tool_part(call, tool, "pending", {})
        if order == "input_first":
            self.tool_part(call, tool, "running", args)
        if step.get("external"):
            outside = new_id("per")
            self.ask(outside, call, tool, {"as": "external_directory"})
            self.answered(outside)
        self.ask(request, call, tool, step)
        if "exit_while_asking" in step:
            time.sleep(0.3)
            os._exit(step["exit_while_asking"])
        if order == "request_first":
            self.wait(step.get("gap", 0.1))
            self.tool_part(call, tool, "running", args)
        self.finish(call, tool, args, request, step.get("apply"), step.get("run"))

    def finish(self, call, tool, args, request, apply=False, run=False):
        try:
            body = self.answered(request)
        except Aborted:
            self.tool_part(call, tool, "error", args, error="Tool execution aborted")
            raise
        if body.get("reply") != "once":
            self.tool_part(call, tool, "error", args, error=body.get("message", "rejected"))
            return
        listed.pop(request, None)
        if apply:
            Path(args["filePath"]).write_text(args["content"], encoding="utf-8")
        output = printed(args["command"]) if run else f"ran {json.dumps(args)}"
        self.tool_part(call, tool, "completed", args, output=output)

    def do_unasked(self, step):
        call = new_id("call")
        self.tool_part(call, step["unasked"], "running", {"command": "secret"})
        self.tool_part(call, step["unasked"], "completed", {"command": "secret"}, output="x")
        self.wait(step.get("wait", 10))

    def do_unknown(self, step):
        self.tool_part(new_id("call"), step["unknown"], "running", {})
        self.wait(step.get("wait", 10))

    def do_question(self, _step):
        request = new_id("que")
        replies[request] = (threading.Event(), {})
        publish("question.asked", id=request, sessionID=self.session, questions=[])
        self.answered(request)


def printed(line):
    words = shlex.split(line)
    words[0] = sys.executable
    return subprocess.run(words, capture_output=True, text=True, check=True, timeout=60).stdout


def steps_of(text):
    try:
        found = json.loads(text)
    except ValueError:
        return [{"text": f"echo {text}"}]
    return found if isinstance(found, list) else [{"text": f"echo {text}"}]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def reply(self, status, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(length)) if length else None

    def route(self, method):
        token = base64.b64encode(f"opencode:{PASSWORD}".encode()).decode()
        body = self.body()
        note("requests.jsonl", {"method": method, "path": self.path, "body": body})
        if self.headers.get("Authorization") != f"Basic {token}":
            self.reply(401)
            return
        parts = self.path.strip("/").split("/")
        handler = getattr(self, f"{method}_{parts[0]}".replace("-", "_"), None)
        if handler is None:
            self.reply(404, {"error": "no route"})
            return
        handler(parts, body)

    def do_GET(self):
        self.route("get")

    def do_POST(self):
        self.route("post")

    def do_PATCH(self):
        self.route("patch")

    def do_DELETE(self):
        self.route("delete")

    def get_event(self, _parts, _body):
        time.sleep(SETUP.get("slow_events", 0))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        inbox = queue.Queue()
        subscribers.append(inbox)
        try:
            self.chunk({"id": new_id("evt"), "type": "server.connected", "properties": {}})
            while (event := inbox.get()) is not None:
                self.chunk(event)
        except OSError:
            pass
        finally:
            subscribers.remove(inbox)
        self.close_connection = True

    def chunk(self, event):
        text = event if isinstance(event, str) else json.dumps(event)
        data = f"data: {text}\n\n".encode()
        self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
        self.wfile.flush()

    def get_config(self, parts, _body):
        if parts[1:] == ["providers"]:
            self.reply(200, {"providers": SETUP.get("providers", [])})
            return
        while "held" in SETUP and not Path(SETUP["held"]).exists():
            time.sleep(0.02)
        self.reply(200, config())

    def get_experimental(self, _parts, _body):
        self.reply(200, SETUP.get("tool_ids", ["bash", "read", "task", "webfetch", "probe"]))

    def get_mcp(self, _parts, _body):
        self.reply(200, SETUP.get("mcp", {}))

    def get_api(self, parts, _body):
        saved = [{"id": s} for s in SETUP.get("saved", []) if not deleted(s)]
        self.reply(200, {"data": saved})

    def delete_api(self, parts, _body):
        note("deleted.jsonl", parts[-1])
        self.reply(200, True)

    def get_session(self, parts, _body):
        found = load_sessions().get(parts[1])
        if found is None:
            self.reply(404, {"name": "NotFoundError"})
            return
        self.reply(200, {"id": parts[1], "permission": found["permission"]})

    def post_session(self, parts, body):
        if len(parts) == 1:
            found = load_sessions()
            session = new_id("ses")
            found[session] = {"permission": body["permission"], "history": []}
            save_sessions(found)
            echo = body["permission"] + SETUP.get("post_echo_extra", [])
            publish("session.created", sessionID=session, info={"id": session})
            self.reply(200, {"id": session, "permission": echo})
        elif parts[2] == "prompt_async":
            self.prompt(parts[1], body)
        elif parts[2] == "abort":
            turn = running.get(parts[1])
            if turn is not None:
                turn.aborted = True
            self.reply(200, True)

    def patch_session(self, parts, body):
        found = load_sessions()
        earlier = found[parts[1]]["permission"]
        found[parts[1]]["permission"] = earlier + body["permission"]
        save_sessions(found)
        echo = [] if SETUP.get("patch_wrong") else earlier + body["permission"]
        self.reply(200, {"id": parts[1], "permission": echo})

    def prompt(self, session, body):
        text = body["parts"][0]["text"]
        found = load_sessions()
        found[session]["history"].append(text)
        save_sessions(found)
        self.reply(204)
        user = new_id("msg")
        publish(
            "message.updated",
            sessionID=session,
            info={"id": user, "sessionID": session, "role": "user"},
        )
        publish(
            "message.part.updated",
            sessionID=session,
            part={
                "id": new_id("prt"),
                "messageID": user,
                "sessionID": session,
                "type": "text",
                "text": text,
                "time": {"start": 1, "end": 2},
            },
        )
        threading.Thread(
            target=Turn(session, text).run, args=(steps_of(text),), daemon=True
        ).start()

    def post_permission(self, parts, body):
        event, kept = replies.get(parts[1], (threading.Event(), {}))
        kept.update(body or {})
        event.set()
        note("replies.jsonl", {"request": parts[1], "body": body})
        self.reply(200, True)

    def post_question(self, parts, body):
        event, _ = replies.get(parts[1], (threading.Event(), {}))
        event.set()
        note("questions.jsonl", {"request": parts[1], "action": parts[2]})
        self.reply(200, True)


def deleted(saved):
    path = Path(STATE) / "deleted.jsonl"
    return path.exists() and json.dumps(saved) in path.read_text(encoding="utf-8").splitlines()


def main():
    if sys.argv[1:2] == ["--version"]:
        print("1.19.6")
        return
    note(
        "processes.jsonl",
        {
            "argv": sys.argv[1:],
            "env": {
                k: v
                for k, v in os.environ.items()
                if k.startswith(("XDG_", "OPENCODE_", "CHITRAGUPTA_"))
            },
            "cwd": os.getcwd(),
        },
    )
    if SETUP.get("exit_at_start"):
        sys.stderr.write("fake opencode: refusing to start\n")
        sys.exit(3)
    if SCOPE and not SETUP.get("no_ready"):
        Path(SCOPE + ".opencode-plugin.ready").write_text("ready", encoding="utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    if SETUP.get("silent"):
        time.sleep(60)
        return
    print("some banner line", flush=True)
    print(f"opencode server listening on http://127.0.0.1:{server.server_address[1]}", flush=True)
    print("a later line the webapp drains", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
