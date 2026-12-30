import { beforeEach, describe, expect, it, vi } from "vitest";

import { answerApproval, cancelReading, chooseScope, interrupt, openSession, rollBack, sendPrompt, startNew } from "@/api/agent";
import { adoptToken } from "@/api/client";
import { listDrafts } from "@/api/drafts";
import type { AgentEvent } from "@/api/generated/webapp/agent-event";

import { eventStream, sse } from "./helpers";

const SESSION = {
  kind: "session",
  seq: 1,
  agent: null,
  session_id: null,
  harness: "claude",
  scope: "read",
  state: "idle",
  resumed: false,
  resume: null,
  binding: null,
  background: false,
} as const;

function tokenWindow() {
  return {
    location: { hash: "#token=abc", pathname: "/" },
    history: { replaceState: vi.fn() },
    sessionStorage: { getItem: () => null, setItem: () => undefined },
  } as unknown as Window;
}

function streaming(chunks: string[]) {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, status: 200, body: eventStream(chunks) });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

function accepted(body: unknown, status = 202) {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, status, json: () => Promise.resolve(body) });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

function sentBody(fetcher: ReturnType<typeof vi.fn>) {
  return [fetcher.mock.calls[0]?.[0], JSON.parse(fetcher.mock.calls[0]?.[1].body)];
}

beforeEach(() => adoptToken(tokenWindow()));

describe("openSession", () => {
  it("posts the tab and hands on each validated event", async () => {
    const fetcher = streaming([sse(SESSION), sse({ kind: "text", seq: 2, agent: null, delta: "hi" } as never)]);
    const read = await openSession("tab-1", null, new AbortController().signal);
    expect(sentBody(fetcher)).toEqual(["/api/agent/session", { tab: "tab-1" }]);
    const seen: AgentEvent[] = [];
    await read((event) => seen.push(event));
    expect(seen.map((event) => event.kind)).toEqual(["session", "text"]);
  });

  it("sends resume when it has a session id", async () => {
    const fetcher = streaming([]);
    await openSession("tab-1", "abc", new AbortController().signal);
    expect(sentBody(fetcher)[1]).toEqual({ tab: "tab-1", resume: "abc" });
  });

  it("sends the last seq the page applied, so the replay holds only later events", async () => {
    const fetcher = streaming([]);
    await openSession("tab-1", "abc", new AbortController().signal, 7);
    expect(sentBody(fetcher)[1]).toEqual({ tab: "tab-1", resume: "abc", after: 7 });
  });

  it("refuses an event that is not JSON, or that does not match the schema", async () => {
    streaming(["data: {nope\n\n"]);
    const bad = await openSession("t", null, new AbortController().signal);
    await expect(bad(() => undefined)).rejects.toMatchObject({ code: "shape", detail: "/" });
    streaming([sse({ ...SESSION, state: "dancing" } as never)]);
    const wrong = await openSession("t", null, new AbortController().signal);
    await expect(wrong(() => undefined)).rejects.toMatchObject({ code: "shape", detail: "/state" });
    streaming(["data: 5\n\n"]);
    const number = await openSession("t", null, new AbortController().signal);
    await expect(number(() => undefined)).rejects.toMatchObject({ code: "shape", detail: "/" });
  });
});

describe("the agent's other routes", () => {
  it("sends a prompt and returns its turn", async () => {
    const fetcher = accepted({ turn: 3 });
    await expect(sendPrompt("t", "hello", { model: null, effort: null })).resolves.toEqual({ turn: 3 });
    expect(sentBody(fetcher)).toEqual(["/api/agent/prompt", { tab: "t", text: "hello" }]);
  });

  it("interrupts and starts a new conversation by the tab", async () => {
    let fetcher = accepted(null);
    await expect(interrupt("t")).resolves.toBeUndefined();
    expect(sentBody(fetcher)).toEqual(["/api/agent/interrupt", { tab: "t" }]);
    fetcher = accepted(null);
    await expect(startNew("t")).resolves.toBeUndefined();
    expect(sentBody(fetcher)).toEqual(["/api/agent/new", { tab: "t" }]);
  });

  it("cancels a reading by its id", async () => {
    const fetcher = accepted(null);
    await expect(cancelReading("t", "r1")).resolves.toBeUndefined();
    expect(sentBody(fetcher)).toEqual(["/api/agent/reading/cancel", { tab: "t", id: "r1" }]);
  });

  it("answers an approval request and returns the verdict", async () => {
    const fetcher = accepted({ verdict: "allow" }, 200);
    await expect(answerApproval("t", "r1", "once")).resolves.toEqual({ verdict: "allow" });
    expect(sentBody(fetcher)).toEqual(["/api/agent/approval", { tab: "t", request: "r1", answer: "once" }]);
  });

  it("refuses an approval answer of the wrong shape", async () => {
    accepted({ verdict: "maybe" }, 200);
    await expect(answerApproval("t", "r1", "deny")).rejects.toMatchObject({ code: "shape" });
  });

  it("binds a draft or returns to reading only, and returns the scope", async () => {
    let fetcher = accepted({ scope: "draft:content/drafts/twin-basics/ch-staleness.md" }, 200);
    await expect(chooseScope("t", "content/drafts/twin-basics/ch-staleness.md")).resolves.toEqual({
      scope: "draft:content/drafts/twin-basics/ch-staleness.md",
    });
    expect(sentBody(fetcher)).toEqual(["/api/agent/scope", { tab: "t", draft: "content/drafts/twin-basics/ch-staleness.md" }]);
    fetcher = accepted({ scope: "read" }, 200);
    await expect(chooseScope("t", null)).resolves.toEqual({ scope: "read" });
    expect(sentBody(fetcher)).toEqual(["/api/agent/scope", { tab: "t", draft: null }]);
  });

  it("rolls the bound draft back and returns what it restored", async () => {
    const rolled = {
      draft: "content/drafts/twin-basics/ch-staleness.md",
      restored_from: "webapp-bind-20261202-101500-ab12",
      saved_as: "webapp-before-rollback-20261202-102000-cd34",
      restored: ["content/drafts/twin-basics/ch-staleness.md"],
      left: [],
    };
    const fetcher = accepted(rolled, 200);
    await expect(rollBack("t")).resolves.toEqual(rolled);
    expect(sentBody(fetcher)).toEqual(["/api/agent/rollback", { tab: "t" }]);
    accepted({ draft: "x" }, 200);
    await expect(rollBack("t")).rejects.toMatchObject({ code: "shape" });
  });
});

describe("listDrafts", () => {
  it("gets the dossier list with the token and validates it", async () => {
    const payload = {
      verb: "draft dossier list",
      command: "python -m chitragupta.draft dossier list",
      version: "7.7.9",
      dossiers_dir: "content/dossiers",
      relpath: "content/dossiers",
      dossiers: [{ name: "twin-basics/ch-staleness", draft_missing: false, draft: "content/drafts/twin-basics/ch-staleness.md", genre: "survey", modified: "2026-12-01T00:00:00Z", folders: ["twin-basics"], title: "Staleness", style: null }],
      notes: [],
    };
    const fetcher = accepted(payload, 200);
    await expect(listDrafts()).resolves.toEqual(payload);
    expect(fetcher.mock.calls[0]?.[0]).toBe("/api/draft/dossier/list");
    expect(fetcher.mock.calls[0]?.[1].headers).toEqual({ Authorization: "Bearer abc" });
  });
});
