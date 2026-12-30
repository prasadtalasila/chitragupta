import { describe, expect, it } from "vitest";

import { applyEvent, type Conversation, emptyConversation } from "@/agent/reduce";
import type { AgentEvent } from "@/api/generated/webapp/agent-event";

type Fields = Record<string, unknown> & { kind: AgentEvent["kind"] };

let seq = 0;

function event(fields: Fields): AgentEvent {
  seq += 1;
  return { seq, agent: null, ...fields } as AgentEvent;
}

function session(fields: Record<string, unknown> = {}): AgentEvent {
  return event({ kind: "session", session_id: null, harness: "claude", scope: "read", state: "idle", resumed: false, resume: null, binding: null, background: false, ...fields });
}

function run(...events: AgentEvent[]): Conversation {
  const state = emptyConversation();
  for (const each of events) applyEvent(state, each);
  return state;
}

describe("applyEvent", () => {
  it("starts empty", () => {
    expect(emptyConversation()).toEqual({ session: null, models: null, items: [], pending: [], answering: {}, lastSeq: 0, running: false, background: false, problem: null, closed: null, feedback: [], rewrites: [], summaries: {}, readings: {} });
  });

  it("keeps the session event and its running state", () => {
    const state = run(session({ state: "running", session_id: "s1" }));
    expect(state.session?.session_id).toBe("s1");
    expect(state.running).toBe(true);
    expect(state.lastSeq).toBe(0);
  });

  it("keeps whether a subagent runs on past its parent's turn", () => {
    expect(run(session({ background: true })).background).toBe(true);
    expect(run(session({ background: true }), session()).background).toBe(false);
  });

  it("adds the person's prompt once, and marks the turn running", () => {
    const prompt = event({ kind: "prompt", text: "hello", turn: 1 });
    const state = run(session(), prompt, { ...prompt, seq: prompt.seq + 100 } as AgentEvent);
    expect(state.items).toEqual([{ kind: "prompt", key: prompt.seq, agent: null, text: "hello", turn: 1 }]);
    expect(state.running).toBe(true);
  });

  it("appends text deltas to the open text item of the same agent", () => {
    const state = run(
      event({ kind: "text", delta: "Hel" }),
      event({ kind: "text", delta: "lo", agent: "sub" }),
      event({ kind: "text", delta: "lo" }),
      event({ kind: "text", delta: " there", agent: "sub" }),
    );
    expect(state.items.map((item) => [item.kind, item.agent, "text" in item ? item.text : ""])).toEqual([
      ["text", null, "Hello"],
      ["text", "sub", "lo there"],
    ]);
  });

  it("opens a new text item after a command or a turn end", () => {
    const state = run(
      event({ kind: "text", delta: "a" }),
      event({ kind: "command", call: "c1", tool: "Bash", subject: "ls" }),
      event({ kind: "text", delta: "b" }),
      event({ kind: "turn_end", stop: "done", session_id: null, resume: null }),
      event({ kind: "text", delta: "c" }),
    );
    expect(state.items.map((item) => item.kind)).toEqual(["text", "command", "text", "end", "text"]);
    expect(state.items.filter((item) => item.kind === "text").map((item) => item.open)).toEqual([false, false, true]);
  });

  it("attaches a result to its command, and ignores one with no command", () => {
    const state = run(
      event({ kind: "command", call: "c1", tool: "Bash", subject: "ls", agent: "sub" }),
      event({ kind: "command", call: "c2", tool: "Read", subject: "a.md" }),
      event({ kind: "result", call: "c1", ok: true, output: "x\n", truncated: true }),
      event({ kind: "result", call: "nope", ok: false, output: "", truncated: false }),
    );
    expect(state.items).toMatchObject([
      { kind: "command", call: "c1", tool: "Bash", subject: "ls", agent: "sub", result: { ok: true, output: "x\n", truncated: true } },
      { kind: "command", call: "c2", result: null },
    ]);
  });

  it("adds a refusal with its message and who refused", () => {
    const state = run(event({ kind: "refusal", call: null, subject: "rm x", reason: "always_denied", message: "Never.", by: "policy" }));
    expect(state.items).toMatchObject([{ kind: "refusal", subject: "rm x", message: "Never.", by: "policy" }]);
  });

  it("ends a turn: closes text, marks the stop, and learns the session id", () => {
    const state = run(
      session(),
      event({ kind: "prompt", text: "go", turn: 1 }),
      event({ kind: "text", delta: "a" }),
      event({ kind: "turn_end", stop: "interrupted", session_id: "s9", resume: "codex resume s9" }),
    );
    expect(state.items.at(-1)).toMatchObject({ kind: "end", stop: "interrupted" });
    expect(state.running).toBe(false);
    expect(state.session?.session_id).toBe("s9");
    expect(state.session?.resume).toBe("codex resume s9");
  });

  it("keeps a known session id when a turn end carries none, and needs no session", () => {
    const kept = run(session({ session_id: "s1", resume: "claude --resume s1" }), event({ kind: "turn_end", stop: "done", session_id: null, resume: null }));
    expect([kept.session?.session_id, kept.session?.resume]).toEqual(["s1", "claude --resume s1"]);
    expect(run(event({ kind: "turn_end", stop: "error", session_id: "s2", resume: null })).session).toBeNull();
  });

  it("adds an error, and a fatal one stops the turn and sets the problem", () => {
    const soft = run(event({ kind: "error", message: "odd line", fatal: false }));
    expect(soft.items).toMatchObject([{ kind: "error", message: "odd line" }]);
    expect(soft.problem).toBeNull();
    const fatal = run(event({ kind: "prompt", text: "go", turn: 1 }), event({ kind: "error", message: "gone", fatal: true }));
    expect(fatal.problem).toBe("gone");
    expect(fatal.running).toBe(false);
  });

  it("records why the server closed the stream, until the next session event", () => {
    const state = run(event({ kind: "closed", why: "superseded" }));
    expect(state.closed).toBe("superseded");
    applyEvent(state, session());
    expect(state.closed).toBeNull();
  });

  it("drops a replayed event whose seq it has seen, and keeps one it missed", () => {
    const state = emptyConversation();
    const first = event({ kind: "text", delta: "a" });
    const missed = event({ kind: "text", delta: "b" });
    expect(applyEvent(state, first)).toBe(true);
    const again = session();
    applyEvent(state, again);
    expect(applyEvent(state, first)).toBe(false);
    expect(applyEvent(state, missed)).toBe(true);
    expect(state.items).toMatchObject([{ text: "ab" }]);
    expect(state.lastSeq).toBe(missed.seq);
  });

  it("starts counting again when a new process numbers its session event below what it has seen", () => {
    const state = run(session({ session_id: "s1" }), event({ kind: "prompt", text: "go", turn: 1 }));
    applyEvent(state, { ...session({ session_id: "s1" }), seq: 1 } as AgentEvent);
    expect(state.lastSeq).toBe(1);
    expect(applyEvent(state, { kind: "text", seq: 2, agent: null, delta: "x" })).toBe(true);
    expect(state.items.map((item) => item.kind)).toEqual(["prompt", "text"]);
  });

  it("adds no line for a rewrite, whose words are beside the text", () => {
    expect(run(session(), event({ kind: "rewrite" })).items).toEqual([]);
  });

  it("clears the conversation when the session id changes, as after New conversation", () => {
    const state = run(session({ session_id: "s1" }), event({ kind: "prompt", text: "go", turn: 1 }));
    applyEvent(state, session({ session_id: null }));
    expect(state.items).toEqual([]);
  });
});
