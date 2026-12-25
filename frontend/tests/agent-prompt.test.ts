import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SESSION_KEY } from "@/agent/tab";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { attached, settle, withToken } from "./agent-server";

beforeEach(() => {
  sessionStorage.clear();
  setActivePinia(createPinia());
  withToken();
});

afterEach(() => {
  useAgentStore().detach();
  vi.useRealTimers();
});

describe("prompting", () => {
  it("sends the draft text, clears it, and keeps it for recall", async () => {
    const { fake, agent } = await attached();
    agent.draftText = "hello";
    expect(agent.canSend).toBe(true);
    await agent.send();
    expect(fake.bodies["/api/agent/prompt"]).toEqual([{ tab: agent.tab, text: "hello" }]);
    expect(agent.draftText).toBe("");
    agent.recall();
    expect(agent.draftText).toBe("hello");
    agent.draftText = "typed";
    agent.recall();
    expect(agent.draftText).toBe("typed");
  });

  it("recalls nothing before a prompt was sent", async () => {
    const { agent } = await attached();
    agent.recall();
    expect(agent.draftText).toBe("");
  });

  it("keeps text typed while the prompt was in flight", async () => {
    const { agent } = await attached();
    agent.draftText = "first";
    const sending = agent.send();
    expect(agent.canSend).toBe(false);
    agent.draftText = "second";
    await sending;
    expect(agent.draftText).toBe("second");
  });

  it("sends nothing when it cannot: blank text, a turn running, no session, offline or a problem", async () => {
    const { fake, agent } = await attached();
    agent.draftText = "   ";
    await agent.send();
    agent.draftText = "x";
    fake.latest().push({ kind: "prompt", seq: 2, agent: null, text: "y", turn: 1 });
    await settle();
    expect(agent.running).toBe(true);
    expect(agent.canSend).toBe(false);
    await agent.send();
    expect(fake.bodies["/api/agent/prompt"]).toBeUndefined();
    agent.$patch({ running: false, problem: "gone" });
    expect(agent.canSend).toBe(false);
    agent.$patch({ problem: null });
    useConnectionStore().link = "offline";
    expect(agent.canSend).toBe(false);
    useConnectionStore().link = "connected";
    agent.$patch({ session: null });
    expect(agent.canSend).toBe(false);
  });

  it("sends nothing while the agent is starting", async () => {
    const { fake, agent } = await attached();
    fake.latest().push({ kind: "session", seq: 2, agent: null, session_id: null, harness: "opencode", scope: "read", state: "starting", resumed: false, resume: null, binding: null, background: false, note: "Starting OpenCode." });
    await settle();
    agent.draftText = "x";
    expect(agent.view).toBe("loading");
    expect(agent.canSend).toBe(false);
    await agent.send();
    expect(fake.bodies["/api/agent/prompt"]).toBeUndefined();
  });

  it("re-attaches and sends once more when the server has no session for the tab", async () => {
    const { fake, agent } = await attached();
    fake.plan("/api/agent/prompt", { status: 404, body: { detail: "this tab has no agent session; open one first" } });
    agent.draftText = "hello";
    await agent.send();
    expect(fake.streams).toHaveLength(2);
    expect(fake.bodies["/api/agent/prompt"]).toHaveLength(2);
    expect(agent.draftText).toBe("");
  });

  it("keeps the text and shows the server's reason when the prompt is refused", async () => {
    const { fake, agent } = await attached();
    fake.plan(
      "/api/agent/prompt",
      { status: 409, body: { detail: "a turn is running; wait for it to end, or interrupt it" } },
      { status: 404 },
      { status: 404 },
      { status: 500 },
    );
    agent.draftText = "hello";
    await agent.send();
    expect(agent.notice).toBe("a turn is running; wait for it to end, or interrupt it");
    expect(agent.draftText).toBe("hello");
    await agent.send();
    expect(agent.notice).toBe("The webapp could not send that (404).");
    await agent.send();
    expect(agent.notice).toBe("The webapp could not send that (500).");
  });

  it("says a prompt could not be sent when the server does not answer", async () => {
    const { fake, agent } = await attached();
    agent.draftText = "hello";
    fake.fetcher.mockRejectedValueOnce(new TypeError("down"));
    await agent.send();
    expect(agent.notice).toBe("The webapp could not send that (no answer).");
  });
});

describe("stopping and starting over", () => {
  it("interrupts the running turn", async () => {
    const { fake, agent } = await attached();
    await agent.stop();
    expect(fake.bodies["/api/agent/interrupt"]).toEqual([{ tab: agent.tab }]);
  });

  it("says why when the interrupt or a new conversation is refused", async () => {
    const { fake, agent } = await attached();
    fake.plan("/api/agent/interrupt", { status: 404, body: { detail: "this tab has no agent session; open one first" } });
    await agent.stop();
    expect(agent.notice).toBe("this tab has no agent session; open one first");
    fake.plan("/api/agent/new", { status: 409, body: { detail: "busy" } });
    await agent.startNew();
    expect(agent.notice).toBe("busy");
  });

  it("starts a new conversation: forgets the session id, the items and any problem", async () => {
    const { fake, agent } = await attached();
    sessionStorage.setItem(SESSION_KEY, "s-1");
    fake.latest().push({ kind: "error", seq: 2, agent: null, message: "gone", fatal: true });
    await settle();
    agent.notice = "old";
    await agent.startNew();
    expect(fake.bodies["/api/agent/new"]).toEqual([{ tab: agent.tab }]);
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull();
    expect(agent.$state).toMatchObject({ items: [], problem: null, notice: null, earlier: false });
  });

  it("tries again by starting a new conversation after a fatal error, and by attaching after a refused start", async () => {
    const { fake, agent } = await attached();
    fake.latest().push({ kind: "error", seq: 2, agent: null, message: "gone", fatal: true });
    await settle();
    expect(agent.view).toBe("error");
    await agent.tryAgain();
    expect(fake.bodies["/api/agent/new"]).toHaveLength(1);
    agent.$patch({ session: null, problem: "refused" });
    await agent.tryAgain();
    expect(fake.streams).toHaveLength(2);
  });

  it("re-attaches before starting a new conversation when the stream is gone", async () => {
    const { fake, agent } = await attached();
    fake.latest().push({ kind: "error", seq: 2, agent: null, message: "gone", fatal: true });
    fake.latest().end();
    await settle();
    expect(fake.streams).toHaveLength(1);
    await agent.tryAgain();
    expect(fake.streams).toHaveLength(2);
    expect(fake.bodies["/api/agent/new"]).toHaveLength(1);
  });
});
