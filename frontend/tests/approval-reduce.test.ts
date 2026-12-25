import { describe, expect, it } from "vitest";

import { applyEvent, type Conversation, emptyConversation } from "@/agent/reduce";
import type { AgentEvent, ApprovalEvent } from "@/api/generated/webapp/agent-event";

let seq = 0;

function event(fields: Record<string, unknown> & { kind: AgentEvent["kind"] }): AgentEvent {
  seq += 1;
  return { seq, agent: null, ...fields } as AgentEvent;
}

function session(sessionId: string | null): AgentEvent {
  return event({ kind: "session", session_id: sessionId, harness: "claude", scope: "read", state: "running", resumed: false, resume: null, binding: null, background: false });
}

function approval(request: string, fields: Partial<ApprovalEvent> = {}): AgentEvent {
  return event({
    kind: "approval",
    request,
    call: `call-${request}`,
    tool: "Bash",
    subject: "ls",
    reason: "other_program",
    why: "It runs a program other than python -m chitragupta.",
    card: "",
    answers: ["once", "conversation", "deny"],
    draft: null,
    bind: null,
    last_lines: [],
    ...fields,
  });
}

function answered(request: string, verdict: "allow" | "deny"): AgentEvent {
  return event({ kind: "answered", request, verdict });
}

function run(state: Conversation, ...events: AgentEvent[]): Conversation {
  for (const each of events) applyEvent(state, each);
  return state;
}

function requests(state: Conversation): string[] {
  return state.pending.map((card) => card.request);
}

describe("the approval cards in the conversation", () => {
  it("keeps each pending approval in the order it arrived", () => {
    const state = run(emptyConversation(), session("s1"), approval("r1"), approval("r2"));
    expect(requests(state)).toEqual(["r1", "r2"]);
    expect(state.items).toEqual([]);
  });

  it("replaces a card in place when a later approval for the same request arrives", () => {
    const state = run(emptyConversation(), approval("r1"), approval("r2"), approval("r1", { card: "moved" }));
    expect(requests(state)).toEqual(["r1", "r2"]);
    expect(state.pending[0]?.card).toBe("moved");
  });

  it.each([
    ["once", "allow", "You allowed this once."],
    ["conversation", "allow", "You allowed this for the rest of the conversation."],
    ["deny", "deny", "You denied this."],
  ] as const)("removes an answered card and says the person answered %s", (answer, verdict, line) => {
    const state = run(emptyConversation(), approval("r1"), approval("r2"));
    state.answering.r1 = answer;
    run(state, answered("r1", verdict));
    expect(requests(state)).toEqual(["r2"]);
    expect(state.answering).toEqual({});
    expect(state.items).toMatchObject([{ kind: "answered", text: line }]);
  });

  it("says a card was allowed when this page sent no answer, and adds nothing for a deny another cause settled", () => {
    const state = run(emptyConversation(), approval("r1"), approval("r2"), answered("r1", "allow"), answered("r2", "deny"));
    expect(state.pending).toEqual([]);
    expect(state.items).toMatchObject([{ kind: "answered", text: "Allowed." }]);
    expect(state.items).toHaveLength(1);
  });

  it("goes by the verdict when the server denied a card the person allowed", () => {
    const state = run(emptyConversation(), approval("r1"));
    state.answering.r1 = "once";
    run(state, answered("r1", "deny"));
    expect(state.items).toEqual([]);
  });

  it("ignores an answer for a card it does not hold", () => {
    const state = run(emptyConversation(), approval("r1"), answered("gone", "allow"));
    expect(requests(state)).toEqual(["r1"]);
  });

  it("clears the cards when the session id changes, as after New conversation", () => {
    const state = run(emptyConversation(), session("s1"), approval("r1"));
    state.answering.r1 = "once";
    run(state, session(null));
    expect(state.pending).toEqual([]);
    expect(state.answering).toEqual({});
  });

  it("keeps the cards when the stream re-attaches to the same process, and drops their replay", () => {
    const card = approval("r1");
    const state = run(emptyConversation(), session("s1"), card);
    run(state, session("s1"), card);
    expect(requests(state)).toEqual(["r1"]);
  });

  it("drops the cards of a process that is gone, and takes the new process's replay", () => {
    const state = run(emptyConversation(), session("s1"), approval("r1"), approval("r2"));
    applyEvent(state, { ...session("s1"), seq: 1 } as AgentEvent);
    expect(state.pending).toEqual([]);
    applyEvent(state, { ...approval("r3"), seq: 2 } as AgentEvent);
    expect(requests(state)).toEqual(["r3"]);
  });
});
