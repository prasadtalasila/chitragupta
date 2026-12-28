import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { HOLD_KEY, SESSION_KEY, TAB_KEY } from "@/agent/tab";

import { attached, server, SESSION, settle, withToken } from "./agent-server";

beforeEach(() => {
  sessionStorage.clear();
  setActivePinia(createPinia());
  withToken();
});

afterEach(() => {
  useAgentStore().detach();
  vi.useRealTimers();
});

describe("attaching", () => {
  it("opens the tab's stream, is connecting until the first event, then connected", async () => {
    const fake = server();
    const agent = useAgentStore();
    const connection = useConnectionStore();
    await agent.attach();
    expect(fake.bodies["/api/agent/session"]).toEqual([{ tab: agent.tab }]);
    expect(connection.link).toBe("connecting");
    expect(agent.view).toBe("loading");
    fake.latest().push(SESSION);
    await settle();
    expect(connection.link).toBe("connected");
    expect(agent.view).toBe("empty");
    expect(agent.session?.scope).toBe("read");
  });

  it("resumes the last session id it saw, which it keeps for the tab", async () => {
    const { fake, agent } = await attached();
    fake.latest().push({ kind: "prompt", seq: 2, agent: null, text: "hi", turn: 1 });
    fake.latest().push({ kind: "turn_end", seq: 3, agent: null, stop: "done", session_id: "s-1", resume: "claude --resume s-1" });
    await settle();
    expect(sessionStorage.getItem(SESSION_KEY)).toBe("s-1");
    expect(agent.view).toBe("conversation");
    await agent.attach();
    expect(fake.bodies["/api/agent/session"]?.at(-1)).toEqual({ tab: agent.tab, resume: "s-1", after: 3 });
  });

  it("does not keep the id of a conversation nobody has written in", async () => {
    const { fake } = await attached();
    fake.latest().push({ ...SESSION, seq: 2, session_id: "s-1", harness: "opencode" });
    await settle();
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull();
    fake.latest().push({ kind: "prompt", seq: 3, agent: null, text: "hi", turn: 1 });
    await settle();
    expect(sessionStorage.getItem(SESSION_KEY)).toBe("s-1");
  });

  it("tells the browser's other tabs when its agent takes or lets go of a draft, and at no other time", async () => {
    const written = vi.spyOn(Storage.prototype, "setItem");
    const told = () => written.mock.calls.filter(([key]) => key === HOLD_KEY).length;
    const { fake } = await attached();
    const binding = { draft: "content/drafts/survey.md", new: false, snapshot: "s", gate: "unchecked" };
    fake.latest().push({ kind: "prompt", seq: 2, agent: null, text: "hi", turn: 1 });
    await settle();
    expect(told()).toBe(0);
    fake.latest().push({ ...SESSION, seq: 3, scope: "draft:content/drafts/survey.md", binding });
    await settle();
    expect(told()).toBe(1);
    fake.latest().push({ ...SESSION, seq: 4, scope: "draft:content/drafts/survey.md", binding });
    fake.latest().push({ ...SESSION, seq: 5 });
    await settle();
    expect(told()).toBe(2);
    written.mockRestore();
  });

  it("notes that earlier turns are not shown when it joins a conversation already under way", async () => {
    const fake = server();
    const agent = useAgentStore();
    await agent.attach();
    fake.latest().push({ ...SESSION, session_id: "s-1" });
    await settle();
    expect(agent.earlier).toBe(true);
    fake.latest().push({ ...SESSION, seq: 2, session_id: null });
    await settle();
    expect(agent.earlier).toBe(true);
  });

  it("goes offline and retries after 1, 2, 4 and 8 seconds, then every 10, and starts over once connected", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const fake = server();
    fake.plan("/api/agent/session", ...Array(6).fill({ status: 503, body: { detail: "the server is stopping" } }));
    const agent = useAgentStore();
    await agent.attach();
    expect(useConnectionStore().link).toBe("offline");
    expect(agent.view).toBe("offline");
    for (const wait of [1000, 2000, 4000, 8000, 10000, 10000]) {
      const before = fake.fetcher.mock.calls.length;
      await vi.advanceTimersByTimeAsync(wait - 1);
      expect(fake.fetcher.mock.calls.length).toBe(before);
      await vi.advanceTimersByTimeAsync(1);
      expect(fake.fetcher.mock.calls.length).toBe(before + 1);
    }
    fake.latest().push(SESSION);
    await settle();
    fake.latest().end();
    await settle();
    const before = fake.fetcher.mock.calls.length;
    await vi.advanceTimersByTimeAsync(1000);
    expect(fake.fetcher.mock.calls.length).toBe(before + 1);
  });

  it("retries when the stream breaks or ends without a closed event, and after the server stops", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const { fake, agent } = await attached();
    fake.latest().fail();
    await settle();
    expect(agent.view).toBe("offline");
    await vi.advanceTimersByTimeAsync(1000);
    fake.latest().push({ ...SESSION, seq: 2 });
    fake.latest().push({ kind: "closed", seq: 3, agent: null, why: "server_stopping" });
    fake.latest().end();
    await settle();
    expect(useConnectionStore().link).toBe("offline");
    expect(fake.streams).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(1000);
    expect(fake.streams).toHaveLength(3);
  });

  it.each([
    [401, "The server refused this page (401)."],
    [403, "The server refused this page (403)."],
    [422, "The agent could not start (422: bad tab)."],
  ])("stops retrying on a %i and says why", async (status, text) => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const fake = server();
    fake.plan("/api/agent/session", { status, body: { detail: "bad tab" } });
    const agent = useAgentStore();
    await agent.attach();
    expect(agent.problem).toContain(text);
    expect(agent.view).toBe("error");
    await vi.advanceTimersByTimeAsync(60_000);
    expect(fake.fetcher).toHaveBeenCalledTimes(1);
  });

  it("says the page has no token without calling the server", async () => {
    adoptToken({ location: { hash: "", pathname: "/" }, sessionStorage: { getItem: () => null } } as unknown as Window);
    const fake = server();
    const agent = useAgentStore();
    await agent.attach();
    expect(agent.problem).toContain("This page has no token.");
    expect(fake.fetcher).not.toHaveBeenCalled();
  });

  it("stops on a superseded stream, and attaches afresh under a new tab key when asked", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const { fake, agent } = await attached();
    sessionStorage.setItem(SESSION_KEY, "s-1");
    const old = agent.tab;
    fake.latest().push({ kind: "closed", seq: 2, agent: null, why: "superseded" });
    fake.latest().end();
    await settle();
    expect(agent.view).toBe("superseded");
    await vi.advanceTimersByTimeAsync(60_000);
    expect(fake.streams).toHaveLength(1);
    await agent.takeOver();
    expect(agent.tab).not.toBe(old);
    expect(sessionStorage.getItem(TAB_KEY)).toBe(agent.tab);
    expect(fake.bodies["/api/agent/session"]?.at(-1)).toEqual({ tab: agent.tab });
    expect(agent.view).toBe("loading");
  });

  it("ignores the end of a stream it replaced or let go of", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const { fake, agent } = await attached();
    await agent.attach();
    agent.detach();
    await settle();
    await vi.advanceTimersByTimeAsync(60_000);
    expect(fake.streams).toHaveLength(2);
    expect(agent.view).toBe("empty");
  });

  it("drops an event it has already applied, without counting a change", async () => {
    const { fake, agent } = await attached();
    const text = { kind: "text", seq: 2, agent: null, delta: "a" };
    fake.latest().push(text);
    await settle();
    const revision = agent.revision;
    fake.latest().push(text);
    await settle();
    expect(agent.revision).toBe(revision);
  });
});
