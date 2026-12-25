import { describe, expect, it } from "vitest";

import { applyEvent, type Conversation, emptyConversation } from "@/agent/reduce";
import type { AgentEvent } from "@/api/generated/webapp/agent-event";

const SESSION = { kind: "session", agent: null, session_id: null, harness: "claude", scope: "read", state: "running", resumed: false, resume: null, binding: null, background: false };

function text(seq: number, delta: string, agent: string | null = null): AgentEvent {
  return { kind: "text", seq, agent, delta };
}

const LIVE: AgentEvent[] = [
  { kind: "prompt", seq: 1, agent: null, text: "go", turn: 1 },
  text(2, "a"),
  text(3, "b"),
  text(4, "c"),
  { kind: "command", seq: 5, agent: null, call: "c1", tool: "Bash", subject: "ls" },
  text(6, "s", "sub"),
  text(8, "d"),
  text(9, "e"),
  { kind: "result", seq: 10, agent: null, call: "c1", ok: true, output: "x", truncated: false },
  { kind: "turn_end", seq: 11, agent: null, stop: "done", session_id: null, resume: null },
];

function joinedAfter(after: number): AgentEvent[] {
  const out: AgentEvent[] = [];
  for (const event of LIVE.filter((each) => each.seq > after)) {
    const last = out.at(-1);
    if (event.kind === "text" && last?.kind === "text" && last.agent === event.agent) out[out.length - 1] = { ...last, seq: event.seq, delta: last.delta + event.delta };
    else out.push(event);
  }
  return out;
}

function applied(state: Conversation, events: AgentEvent[]): Conversation {
  for (const event of events) applyEvent(state, event);
  return state;
}

function shown(state: Conversation) {
  return state.items.map((item) => ({ ...item, key: 0 }));
}

const START = { ...SESSION, seq: 0 } as AgentEvent;
const AGAIN = { ...SESSION, seq: 12 } as AgentEvent;

describe("a replay of joined text", () => {
  const live = applied(emptyConversation(), [START, ...LIVE]);

  it("renders a full replay, to an older page or after 0, as the live stream did", () => {
    const replayed = applied(emptyConversation(), [AGAIN, ...joinedAfter(0)]);
    expect(joinedAfter(0).filter((event) => event.kind === "text").map((event) => event.delta)).toEqual(["abc", "s", "de"]);
    expect(shown(replayed)).toEqual(shown(live));
    expect(replayed.lastSeq).toBe(live.lastSeq);
  });

  it.each([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 40])("gives a page that saw up to %i the same items, with no gap and no duplicate", (after) => {
    const page = applied(emptyConversation(), [START, ...LIVE.filter((event) => event.seq <= after)]);
    applied(page, [AGAIN, ...joinedAfter(after)]);
    expect(shown(page)).toEqual(shown(live));
    const keys = page.items.map((item) => item.key);
    expect(keys).toEqual([...keys].sort((x, y) => x - y));
    expect(new Set(keys).size).toBe(keys.length);
  });
});
