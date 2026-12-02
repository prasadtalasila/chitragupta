import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useAgentStore } from "@/stores/agent";

import { attached, settle, withToken } from "./agent-server";

const APPROVAL = "/api/agent/approval";

function approval(seq: number, request: string, fields: Record<string, unknown> = {}) {
  return {
    kind: "approval",
    seq,
    agent: null,
    request,
    call: null,
    tool: "Bash",
    subject: "python -m chitragupta.draft spec sign content/drafts/x --by A",
    reason: "sign_off",
    why: "It records a sign-off in your name.",
    card: "This records that YOU approved outline x at digest d1.",
    answers: ["once", "deny"],
    draft: null,
    bind: null,
    last_lines: [],
    ...fields,
  };
}

beforeEach(() => {
  sessionStorage.clear();
  setActivePinia(createPinia());
  withToken();
});

afterEach(() => useAgentStore().detach());

describe("answering a card", () => {
  it("blocks sending while a card waits", async () => {
    const { fake, agent } = await attached();
    agent.draftText = "hello";
    expect(agent.canSend).toBe(true);
    fake.latest().push(approval(2, "r1"));
    await settle();
    expect(agent.waiting).toBe(true);
    expect(agent.canSend).toBe(false);
    fake.latest().push({ kind: "answered", seq: 3, agent: null, request: "r1", verdict: "deny" });
    await settle();
    expect(agent.waiting).toBe(false);
    expect(agent.canSend).toBe(true);
  });

  it("posts one answer for a double click, and stays busy until the server's answered event", async () => {
    const { fake, agent } = await attached();
    fake.latest().push(approval(2, "r1"));
    await settle();
    fake.plan(APPROVAL, { status: 200, body: { verdict: "allow" } });
    void agent.answer("r1", "once");
    void agent.answer("r1", "once");
    await settle();
    expect(fake.bodies[APPROVAL]).toEqual([{ tab: agent.tab, request: "r1", answer: "once" }]);
    expect(agent.answering).toEqual({ r1: "once" });
    fake.latest().push({ kind: "answered", seq: 3, agent: null, request: "r1", verdict: "allow" });
    await settle();
    expect(agent.pending).toEqual([]);
    expect(agent.answering).toEqual({});
    expect(agent.items.at(-1)).toMatchObject({ kind: "answered", text: "You allowed this once." });
  });

  it.each([
    [{ status: 500 }, "The webapp could not send that (500)."],
    [{ status: 422, body: { detail: "that answer is not offered for this request" } }, "that answer is not offered for this request"],
  ])("keeps the card and shows why beside its buttons when the answer is refused (%j)", async (refusal, text) => {
    const { fake, agent } = await attached();
    fake.latest().push(approval(2, "r1"));
    await settle();
    fake.plan(APPROVAL, refusal);
    await agent.answer("r1", "conversation");
    expect(agent.pending.map((card) => card.request)).toEqual(["r1"]);
    expect(agent.answering).toEqual({});
    expect(agent.cardNotice).toEqual({ request: "r1", text });
  });

  it("clears the last refusal when the person answers again", async () => {
    const { fake, agent } = await attached();
    fake.latest().push(approval(2, "r1"));
    await settle();
    fake.plan(APPROVAL, { status: 500 }, { status: 200, body: { verdict: "deny" } });
    await agent.answer("r1", "deny");
    await agent.answer("r1", "deny");
    expect(agent.cardNotice).toBeNull();
  });

  it("removes a card the server had already settled, and says so", async () => {
    const { fake, agent } = await attached();
    fake.latest().push(approval(2, "r1"));
    fake.latest().push(approval(3, "r2"));
    await settle();
    fake.plan(APPROVAL, { status: 404, body: { detail: "no approval request of this session has that id" } });
    await agent.answer("r1", "once");
    expect(agent.pending.map((card) => card.request)).toEqual(["r2"]);
    expect(agent.notice).toBe("This request was already settled.");
  });

  it("shows the fresh card when a sign-off's digest moved, with the server's reason", async () => {
    const { fake, agent } = await attached();
    fake.latest().push(approval(2, "r1"));
    await settle();
    const detail = "what this sign-off records has changed; read the new card";
    fake.plan(APPROVAL, { status: 409, body: { detail } });
    await agent.answer("r1", "once");
    fake.latest().push(approval(3, "r1", { card: "This records that YOU approved outline x at digest d2." }));
    await settle();
    expect(agent.pending).toHaveLength(1);
    expect(agent.pending[0]?.card).toContain("digest d2");
    expect(agent.cardNotice).toEqual({ request: "r1", text: detail });
    expect(agent.answering).toEqual({});
  });

  it("drops the waiting cards on a new conversation, and on taking over in a new tab", async () => {
    const { fake, agent } = await attached();
    fake.latest().push(approval(2, "r1"));
    await settle();
    agent.answering.r1 = "once";
    await agent.startNew();
    expect(agent.pending).toEqual([]);
    expect(agent.answering).toEqual({});
    fake.latest().push(approval(3, "r2"));
    await settle();
    agent.answering.r2 = "deny";
    await agent.takeOver();
    expect(agent.pending).toEqual([]);
    expect(agent.answering).toEqual({});
  });
});
