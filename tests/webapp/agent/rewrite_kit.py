from chitragupta.core import config
from chitragupta.core.review._claim_span import span_at
from chitragupta.core.review.feedback.rewrite_place import selected_at
from chitragupta.webapp.agent._rewrite_rounds import NewRewrite
from tests.webapp.agent.test_session import _drained
from tests.webapp.authored import SURVEY

WORDS = "Threshold push matched that volume"
REPLY = "Threshold push sent as little"
OTHER = "Marking staleness explicitly"
TIGHTEN = "Say the same in fewer words."


def text(delta, agent=None):
    return {"kind": "text", "agent": agent, "delta": delta}


def ran(agent=None, tool="Bash", call="c1"):
    return {"kind": "command", "agent": agent, "call": call, "tool": tool, "subject": "ls"}


def end(stop="done"):
    return {"kind": "turn_end", "agent": None, "stop": stop, "session_id": "s", "resume": None}


def span_of(words, draft=SURVEY):
    held = (config.PROJECT_ROOT / draft).read_text(encoding="utf-8")
    start = held.index(words)
    return span_at(held, start, start + len(words))


def new(words=WORDS, draft=SURVEY, **more):
    path = config.PROJECT_ROOT / draft
    selected = selected_at(path, path.read_text(encoding="utf-8"), span_of(words, draft))
    given = {
        "draft": draft,
        "action": "tighten",
        "label": "Tighten",
        "short": "Tighten",
        "instruction": TIGHTEN,
        "ground": False,
    }
    return NewRewrite(**{**given, **more}, selected=selected)


class Kit:
    def __init__(self, session, adapter):
        self.session, self.adapter = session, adapter
        self.sent = []

        async def send(said):
            self.sent.append(said)

        adapter.send = send
        self.live = None

    async def open(self):
        await self.session.start()
        self.live = self.session.attach()

    async def begin(self, asked=None):
        await self.open()
        return await self.session.rewrite(asked or new(), None)

    async def say(self, *items):
        for item in items:
            self.adapter.queue.put_nowait(item)
        await _drained(self.adapter)

    def seen(self, subscriber=None):
        found, queue = [], (subscriber or self.live)._queue
        while not queue.empty():
            event = queue.get_nowait()
            if event is not None:
                found.append(event)
        return found

    def rewrites(self):
        return [event for event in self.seen() if event["kind"] == "rewrite"]


def said(events):
    return [event["delta"] for event in events if event["kind"] == "text"]
