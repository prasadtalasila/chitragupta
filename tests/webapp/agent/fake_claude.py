import json
import os
import queue
import shlex
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

STATE = os.environ.get("FAKE_CLAUDE_STATE")
MODELS = [
    {
        "value": "model-a",
        "displayName": "Model A",
        "resolvedModel": "model-a-1",
        "supportedEffortLevels": ["low", "high"],
    },
    {"value": "model-b", "displayName": "Model B"},
]
INTERRUPT_REPLY = "The user doesn't want to proceed with this tool use."

inbox = queue.Queue()
held = []


def emit(message):
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def pump():
    for line in sys.stdin:
        if line.strip():
            inbox.put(json.loads(line))
    inbox.put(None)


def take(timeout=None):
    if held:
        return held.pop(0)
    try:
        return inbox.get(timeout=timeout)
    except queue.Empty:
        return "idle"


def apply(tool, given):
    path = Path(given["file_path"])
    if tool == "Write":
        path.write_text(given["content"], encoding="utf-8")
        return
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(given["old_string"], given["new_string"], 1), encoding="utf-8")


def planned():
    path = os.environ.get("FAKE_CLAUDE_STEPS")
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else None


def arguments():
    argv = sys.argv[1:]
    resume = argv[argv.index("--resume") + 1] if "--resume" in argv else None
    return argv, resume


def run(line, times):
    words = shlex.split(line)
    words[0] = sys.executable if words[0] == "python" else words[0]
    found = []
    for _ in range(times):
        try:
            done = subprocess.run(
                words,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
        except subprocess.TimeoutExpired as expired:
            found.append(
                {
                    "code": -1,
                    "stdout": str(expired.stdout),
                    "stderr": f"timed out: {expired.stderr}",
                }
            )
            continue
        found.append({"code": done.returncode, "stdout": done.stdout, "stderr": done.stderr})
    return json.dumps(found)


class Session:
    def __init__(self):
        argv, resume = arguments()
        self.id = resume or str(uuid.uuid4())
        self.history = self.load() if resume else []
        self.linger = 0.0
        self.tasks = []
        self.record(argv)

    def path(self):
        return Path(STATE) / f"{self.id}.json"

    def load(self):
        return json.loads(self.path().read_text(encoding="utf-8"))

    def save(self):
        if STATE:
            self.path().write_text(json.dumps(self.history), encoding="utf-8")

    def record(self, argv):
        if STATE:
            entry = {
                "argv": argv,
                "scope": os.environ.get("CHITRAGUPTA_WRITE_SCOPE_FILE"),
                "keeps_directory": os.environ.get("CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR"),
                "cwd": os.getcwd(),
            }
            with open(Path(STATE) / "runs.jsonl", "a", encoding="utf-8") as runs:
                runs.write(json.dumps(entry) + "\n")

    def base(self, kind, **fields):
        return {"type": kind, "session_id": self.id, **fields}

    def assistant(self, block):
        content = {"role": "assistant", "content": [block]}
        return self.base("assistant", message=content, parent_tool_use_id=None)

    def finish(self, stopped=None):
        if stopped:
            emit(
                self.base(
                    "result",
                    subtype="error_during_execution",
                    is_error=True,
                    terminal_reason=stopped,
                )
            )
        else:
            emit(
                self.base("result", subtype="success", is_error=False, terminal_reason="completed")
            )

    def control(self, message, pending=()):
        request = message["request"]
        if request["subtype"] == "interrupt":
            for waiting in pending:
                emit({"type": "control_cancel_request", "request_id": waiting})
            if self.tasks:
                self.background([])
            emit(
                {
                    "type": "control_response",
                    "response": {
                        "subtype": "success",
                        "request_id": message["request_id"],
                        "response": {"still_queued": []},
                    },
                }
            )
            return "interrupted"
        listed = {"models": MODELS} if os.environ.get("FAKE_CLAUDE_MODELS") else {}
        time.sleep(float(os.environ.get("FAKE_CLAUDE_LIST_DELAY") or 0))
        emit(
            {
                "type": "control_response",
                "response": {
                    "subtype": "success",
                    "request_id": message["request_id"],
                    "response": {"commands": [], "pid": os.getpid(), **listed},
                },
            }
        )
        return None

    def wait_quietly(self, seconds):
        deadline = time.monotonic() + seconds
        while (left := deadline - time.monotonic()) > 0:
            message = take(left)
            if message == "idle":
                return None
            if message is None:
                held.append(None)
                return None
            if message.get("type") == "control_request" and self.control(message):
                return "aborted_streaming"
            held.append(message)
        return None

    def text(self, step):
        text, chunks, delay = step["text"], step.get("chunks", 1), step.get("delay", 0.0)
        size = max(1, -(-len(text) // chunks))
        sent = ""
        for start in range(0, len(text), size):
            piece = text[start : start + size]
            emit(
                self.base(
                    "stream_event",
                    event={
                        "type": "content_block_delta",
                        "index": 0,
                        "delta": {"type": "text_delta", "text": piece},
                    },
                    parent_tool_use_id=None,
                )
            )
            sent += piece
            if delay and self.wait_quietly(delay):
                emit(self.assistant({"type": "text", "text": sent}))
                return "aborted_streaming"
        emit(self.assistant({"type": "text", "text": text}))
        return None

    def ask(self, step):
        call, request = "toolu_" + uuid.uuid4().hex[:12], str(uuid.uuid4())
        agent = {"agent_id": step["agent"]} if "agent" in step else {}
        emit(
            {
                **self.assistant(
                    {"type": "tool_use", "id": call, "name": step["tool"], "input": step["input"]}
                ),
                **agent,
            }
        )
        emit(
            {
                "type": "control_request",
                "request_id": request,
                "request": {
                    "subtype": "can_use_tool",
                    "tool_name": step["tool"],
                    "input": step["input"],
                    "tool_use_id": call,
                    **agent,
                },
            }
        )
        return call, request

    def answers(self, requests):
        found = {}
        while len(found) < len(requests):
            message = take()
            if message is None:
                sys.exit(0)
            if message.get("type") == "control_request":
                if self.control(message, pending=[r for r in requests if r not in found]):
                    return None
                continue
            response = message.get("response", {})
            if message.get("type") == "control_response" and response["request_id"] in requests:
                found[response["request_id"]] = response["response"]
                continue
            held.append(message)
        return found

    def together(self, steps):
        asked = [self.ask(step) for step in steps]
        found = self.answers([request for _, request in asked])
        if found is None:
            for call, _ in asked:
                self.result(call, INTERRUPT_REPLY, True)
            return "aborted_tools"
        for step, (call, request) in zip(steps, asked, strict=True):
            self.reply(step, call, found[request])
        return None

    def reply(self, step, call, answer):
        agent = step.get("agent")
        if answer["behavior"] == "allow" and step.get("run"):
            ran = run(answer["updatedInput"]["command"], step["run"])
            done = json.loads(ran)[0]
            failed = bool(step.get("raw") and done["code"])
            if step.get("raw"):
                ran = done["stdout"]
            if failed:
                ran = f"Exit code {done['code']}\n{ran}{done['stderr']}"
            self.result(call, ran, failed, agent)
        elif answer["behavior"] == "allow":
            if step.get("apply"):
                apply(step["tool"], answer["updatedInput"])
            ran = f"ran {json.dumps(answer['updatedInput'], sort_keys=True)}"
            self.result(call, ran, False, agent)
        else:
            self.result(call, answer["message"], True, agent)

    def result(self, call, content, error, agent=None):
        block = {"type": "tool_result", "tool_use_id": call, "content": content, "is_error": error}
        by = {"agent_id": agent, "parent_tool_use_id": "toolu_agent"} if agent else {}
        message = {"role": "user", "content": [block]}
        emit({**self.base("user", message=message, parent_tool_use_id=None), **by})

    def background(self, tasks):
        self.tasks = list(tasks)
        listed = [{"task_id": task, "task_type": "local_agent"} for task in tasks]
        emit(self.base("system", subtype="background_tasks_changed", tasks=listed))

    def mystery(self, step):
        emit(
            {
                "type": "control_request",
                "request_id": "mystery_1",
                "request": {"subtype": step["control"]},
            }
        )
        while True:
            message = take()
            if message.get("type") == "control_response":
                break
            held.append(message)
        return self.text({"text": f"answered {message['response']['subtype']}"})

    def step(self, step):
        if "exit" in step:
            sys.stderr.write(step.get("stderr", ""))
            sys.stderr.flush()
            os._exit(step["exit"])
        if "over" in step:
            return self.finish()
        if "wait" in step:
            return self.wait_quietly(step["wait"])
        if "echo" in step:
            message = {"role": "user", "content": "the prompt"}
            return emit({**self.base("user", message=message), "isReplay": True})
        if "linger" in step:
            self.linger = step["linger"]
            return self.text({"text": "lingering"})
        if "recall" in step:
            return self.text({"text": " | ".join(self.history)})
        if "control" in step:
            return self.mystery(step)
        if "background" in step:
            return self.background(step["background"])
        if "together" in step:
            return self.together(step["together"])
        if "tool" in step:
            return self.together([step])
        return self.text(step)

    def turn(self, text):
        self.history.append(text)
        self.save()
        emit(self.base("system", subtype="init", cwd=os.getcwd(), tools=["Task", "Bash", "Read"]))
        try:
            steps = json.loads(text)
        except ValueError:
            steps = planned() or [{"text": os.environ.get("FAKE_CLAUDE_REPLY", text)}]
        later = [step for step in steps if "later" in step]
        for step in [step for step in steps if "later" not in step]:
            stopped = self.step(step)
            if stopped:
                return self.finish(stopped)
        self.finish()
        for step in later:
            for each in step["later"]:
                self.step(each)
        return None


def main():
    session = Session()
    threading.Thread(target=pump, daemon=True).start()
    while True:
        message = take()
        if message is None:
            time.sleep(session.linger)
            return 0
        if message.get("type") == "control_request":
            session.control(message)
        elif message.get("type") == "user":
            session.turn(message["message"]["content"])


if __name__ == "__main__":
    sys.exit(main())
