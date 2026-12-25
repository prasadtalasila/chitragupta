import { describe, expect, it } from "vitest";

import { applyEvent, type Conversation, emptyConversation } from "@/agent/reduce";
import type { AgentEvent, Binding, GateEvent, RollbackEvent } from "@/api/generated/webapp/agent-event";

const DRAFT = "content/drafts/twin-basics/ch-staleness.md";
const OTHER = "content/drafts/dt-overview/survey.md";

let seq = 0;

function event(fields: Record<string, unknown> & { kind: AgentEvent["kind"] }): AgentEvent {
  seq += 1;
  return { seq, agent: null, ...fields } as AgentEvent;
}

function bound(draft: string, fields: Partial<Binding> = {}): Binding {
  return { draft, new: false, snapshot: "webapp-bind-20261202-101500-ab12", gate: "unchecked", ...fields };
}

function session(binding: Binding | null, fields: Record<string, unknown> = {}): AgentEvent {
  const scope = binding ? `draft:${binding.draft}` : "read";
  return event({ kind: "session", session_id: "s1", harness: "claude", scope, state: "idle", resumed: false, resume: null, binding, ...fields });
}

function gate(ok: boolean, draft = DRAFT): GateEvent {
  const unknown = ok ? [] : [{ line: 12, citekey: "<citekey>", status: null }];
  const files = [{ path: draft, ok, citations: 3, unknown, outside: null, said: "1 of 3 citations is not a parsed paper in your corpus: sample_dt_sync_2023" }];
  return event({ kind: "gate", draft, trigger: "call", call: "toolu_1", verdict: ok ? 0 : 1, ok, files, problem: null, notes: [] }) as GateEvent;
}

function rollback(): RollbackEvent {
  return event({
    kind: "rollback",
    draft: DRAFT,
    restored_from: "webapp-bind-20261202-101500-ab12",
    saved_as: "webapp-before-rollback-20261202-102000-cd34",
    restored: [DRAFT],
    left: [],
  }) as RollbackEvent;
}

function text(delta: string): AgentEvent {
  return event({ kind: "text", delta });
}

function command(): AgentEvent {
  return event({ kind: "command", call: "toolu_1", tool: "Edit", subject: DRAFT });
}

function run(...events: AgentEvent[]): Conversation {
  const state = emptyConversation();
  for (const each of events) applyEvent(state, each);
  return state;
}

function kinds(state: Conversation): string[] {
  return state.items.map((item) => item.kind);
}

describe("a change of scope", () => {
  it("adds a line naming the draft the person let the agent write", () => {
    const state = run(session(null), session(bound(DRAFT)));
    expect(state.items).toEqual([{ kind: "scope", key: seq, agent: null, draft: DRAFT }]);
    expect(state.session?.binding?.draft).toBe(DRAFT);
  });

  it("adds a line for each move, and one for reading only again in a conversation under way", () => {
    const state = run(session(null), session(bound(DRAFT)), session(bound(OTHER)), session(null));
    expect(state.items.map((item) => (item.kind === "scope" ? item.draft : item.kind))).toEqual([DRAFT, OTHER, null]);
  });

  it("says nothing for the first session event, a reconnect at the same scope, or reading only in an empty conversation", () => {
    expect(run(session(bound(DRAFT))).items).toEqual([]);
    expect(run(session(null), session(null)).items).toEqual([]);
    const state = run(session(bound(DRAFT)));
    state.items = [];
    applyEvent(state, session(null));
    expect(state.items).toEqual([]);
  });

  it("keeps the conversation and says the change when the session event names the id the page did not know yet", () => {
    const state = run(session(null, { session_id: null }), event({ kind: "prompt", text: "go", turn: 1 }), session(bound(DRAFT)));
    expect(kinds(state)).toEqual(["prompt", "scope"]);
    expect(state.session?.session_id).toBe("s1");
  });

  it("says nothing when the session changes, or a new process numbers its events afresh", () => {
    expect(run(session(null), session(bound(DRAFT), { session_id: "s2" })).items).toEqual([]);
    const state = run(session(null), event({ kind: "text", delta: "hi" }), event({ kind: "text", delta: "!" }));
    applyEvent(state, { ...session(bound(DRAFT)), seq: 1 } as AgentEvent);
    expect(kinds(state)).toEqual(["text"]);
  });
});

describe("the gate", () => {
  it("adds each gate as an item and moves the bound draft's mark to its verdict", () => {
    const state = run(session(bound(DRAFT)), gate(false));
    expect(state.items).toEqual([{ kind: "gate", key: seq, agent: null, gate: expect.objectContaining({ ok: false, draft: DRAFT }) }]);
    expect(state.session?.binding?.gate).toBe("fail");
    applyEvent(state, gate(true));
    expect(state.session?.binding?.gate).toBe("pass");
    expect(kinds(state)).toEqual(["gate", "gate"]);
  });

  it("leaves the mark alone for a gate of another draft, or with nothing bound", () => {
    const state = run(session(bound(DRAFT, { gate: "pass" })), gate(false, OTHER));
    expect(state.session?.binding?.gate).toBe("pass");
    const unbound = run(session(null), gate(false));
    expect(unbound.session?.binding).toBeNull();
    expect(kinds(unbound)).toEqual(["gate"]);
    expect(kinds(run(gate(true)))).toEqual(["gate"]);
  });

  it("keeps streaming text in one block and puts the gates it interrupted after it", () => {
    const state = run(session(bound(DRAFT)), text("One se"), gate(true), gate(false), text("ntence made precise."));
    expect(kinds(state)).toEqual(["text", "gate", "gate"]);
    expect(state.items[0]).toMatchObject({ kind: "text", text: "One sentence made precise." });
  });

  it("keeps a gate after the command it followed", () => {
    const state = run(session(bound(DRAFT)), text("Before."), command(), gate(true), text("After."));
    expect(kinds(state)).toEqual(["text", "command", "gate", "text"]);
    const streaming = run(session(bound(DRAFT)), command(), text("Wri"), gate(true), text("ting."));
    expect(kinds(streaming)).toEqual(["command", "text", "gate"]);
    expect(streaming.items[1]).toMatchObject({ text: "Writing." });
  });

  it("starts a new block after a gate once the text it interrupted has closed", () => {
    const state = run(session(bound(DRAFT)), text("Done."), event({ kind: "turn_end", stop: "end_turn", session_id: "s1", resume: null }), gate(true), text("Next."));
    expect(kinds(state)).toEqual(["text", "end", "gate", "text"]);
  });
});

describe("a rollback", () => {
  it("adds an item holding what the server restored and left", () => {
    const event = rollback();
    expect(run(session(bound(DRAFT)), event).items).toEqual([{ kind: "rollback", key: event.seq, agent: null, rollback: event }]);
  });
});

describe("an answer of For this draft", () => {
  it("says the person allowed it for the draft", () => {
    const card = event({
      kind: "approval", request: "r1", call: "toolu_1", tool: "Edit", subject: DRAFT, reason: "first_write", why: "", card: "",
      answers: ["once", "draft", "deny"], draft: null, bind: DRAFT, last_lines: [],
    });
    const state = run(session(null), card);
    state.answering.r1 = "draft";
    applyEvent(state, event({ kind: "answered", request: "r1", verdict: "allow" }));
    expect(state.items.at(-1)).toMatchObject({ kind: "answered", text: "You allowed this for the draft." });
  });
});
