import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import PaperUsage from "@/paper/PaperUsage.vue";
import ReaderScreen from "@/screens/ReaderScreen.vue";

import { explorerServer } from "./explorer-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { INTEROP, SYNC, settle, stubPage, text } from "./paper-dom";

const SURVEY = "dt-overview/survey";
const TRUST = "dt-overview/trust-chapter";

function row(draft: string, verdict: string, path: string | null, extra = {}) {
  return {
    draft,
    path,
    citekey: INTEROP,
    in_ledger: true,
    title: null,
    topics: [],
    verdicts: [verdict],
    judgements: [{ verdict, relevance: "", claim: verdict === "kept" ? "States the interop claim." : "", query: "", reason: verdict === "kept" ? "" : "Out of scope.", file: verdict === "kept" ? "evidence.md" : "rejected.md", line: 1 }],
    citations: verdict === "kept" ? [{ section: "2. Interop", line: 4, text: "x" }] : [],
    ...extra,
  };
}

function payload(rows: unknown[], extra = {}) {
  return { verb: "draft dossier discover", command: "c", version: "9.9.1", view: "paper", group_by: "paper", filters: { paper: null, title: null, draft: null, topic: null, verdict: null, query: null, group_by: "paper" }, summary: { drafts: 0, papers: 0, kept: 0, rejected: 0, cited: 0, citations: 0 }, rows, gaps: [], drafts_read: 2, truncated: false, total: 2, notes: [], ...extra };
}

function serve(body: unknown) {
  const fetcher = vi.fn(() => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) }));
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

async function pane(citekey = INTEROP) {
  const key = ref(citekey);
  const mounted = await mountWithApp({ render: () => h(PaperUsage, { citekey: key.value }) }, {}, "/");
  await settle();
  return { ...mounted, key };
}

beforeEach(stubPage);
afterEach(unmountAll);

describe("the usage pane", () => {
  it("renders one row per draft from the payload", async () => {
    const fetcher = serve(payload([row(SURVEY, "kept", "content/drafts/dt-overview/survey.md"), row(SURVEY, "rejected", "content/drafts/dt-overview/survey.md")]));
    await pane();
    expect(document.querySelectorAll("[data-usage-row]")).toHaveLength(2);
    const rows = [...document.querySelectorAll("[data-usage-row]")].map((found) => found.textContent);
    expect(rows[0]).toContain("kept");
    expect(rows[0]).toContain("States the interop claim.");
    expect(rows[0]).toContain("2. Interop");
    expect(rows[1]).toContain("rejected");
    expect(rows[1]).toContain("Out of scope.");
    expect(String((fetcher.mock.calls[0] as unknown[])[0])).toContain(`paper=${INTEROP}`);
    expect(String((fetcher.mock.calls[0] as unknown[])[0])).toContain("limit=100");
  });

  it("says when no draft uses the paper", async () => {
    serve(payload([]));
    await pane();
    expect(text()).toContain("Not used in any draft");
  });

  it("shows the gap count when the answer is incomplete", async () => {
    serve(payload([], { gaps: [{ draft: SURVEY, file: "evidence.md", line: 3, why: "no claim" }, { draft: SURVEY, file: "evidence.md", line: 9, why: "no claim" }] }));
    await pane();
    expect(text()).toContain("2 dossier blocks could not be read");
  });

  it("refetches when the citekey changes", async () => {
    const fetcher = serve(payload([]));
    const { key } = await pane();
    key.value = SYNC;
    await settle();
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(String((fetcher.mock.calls[1] as unknown[])[0])).toContain(`paper=${SYNC}`);
  });

  it("links each draft by its key, and shows a missing file without a link", async () => {
    serve(payload([row(SURVEY, "kept", null), row(TRUST, "kept", "content/drafts/dt-overview/trust-chapter.tex")]));
    await pane();
    const links = [...document.querySelectorAll<HTMLAnchorElement>("[data-usage-row] a")];
    expect(links).toHaveLength(1);
    expect(links[0]?.getAttribute("href")).toBe("#/drafts/dt-overview/trust-chapter");
    const rows = document.querySelectorAll("[data-usage-row]");
    expect(rows[0]?.querySelector("a")).toBeNull();
    expect(rows[0]?.textContent).toContain(SURVEY);
  });

  it("says when the list is cut", async () => {
    serve(payload([row(SURVEY, "kept", null)], { truncated: true }));
    await pane();
    expect(text()).toContain("Showing the first 100; see all in Usage");
    expect(document.querySelector<HTMLAnchorElement>('a[href="#/corpus/usage"]')).not.toBeNull();
  });

  it("shows the empty state when no draft uses the paper", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ refusal: { reason: "not_found", message: "no judgements", exit_code: 1 } }) })));
    await pane();
    expect(text()).toContain("Not used in any draft");
    expect(text()).not.toContain("no judgements");
    expect(document.querySelector("[aria-busy]")).toBeNull();
  });

  it("says plainly when the read fails", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ detail: "boom" }) })));
    await pane();
    expect(text()).toContain("The list could not load (500");
    expect(text()).not.toContain("Not used in any draft");
  });

  it("says the server is not answering, and stops loading", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    await pane();
    expect(text()).toContain("The server is not answering.");
    expect(text()).not.toContain("Loading usage");
    expect(document.querySelector("[aria-busy]")).toBeNull();
  });
});

describe("the usage pane, out of order", () => {
  it("ignores an answer, or a failure, for a citekey no longer shown", async () => {
    const late: (() => void)[] = [];
    const reply = (body: unknown, ok: boolean) => ({ ok, status: ok ? 200 : 500, json: () => Promise.resolve(body) });
    vi.stubGlobal("fetch", vi.fn((path: string) => (String(path).includes(INTEROP) ? new Promise((done) => late.push(() => done(reply(payload([row(SURVEY, "kept", null)]), true)))) : Promise.resolve(reply(payload([]), true)))));
    const { key } = await pane();
    key.value = SYNC;
    await settle();
    late[0]?.();
    await settle();
    expect(text()).toContain("Not used in any draft");
    expect(document.querySelectorAll("[data-usage-row]")).toHaveLength(0);
  });

  it("ignores a failure for a citekey no longer shown", async () => {
    const late: (() => void)[] = [];
    vi.stubGlobal("fetch", vi.fn((path: string) => (String(path).includes(INTEROP)
      ? new Promise((_, fail) => late.push(() => fail(new TypeError("network"))))
      : Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(payload([])) }))));
    const { key } = await pane();
    key.value = SYNC;
    await settle();
    late[0]?.();
    await settle();
    expect(text()).toContain("Not used in any draft");
  });

  it("falls back to the relevance when a judgement has no claim or reason", async () => {
    serve(payload([row(SURVEY, "kept", null, { judgements: [{ verdict: "kept", relevance: "Background.", claim: "", query: "", reason: "", file: "evidence.md", line: 1 }] })]));
    await pane();
    expect(text()).toContain("kept: Background.");
  });
});

describe("the reader's Usage tab", () => {
  it("fetches nothing until the Usage tab is chosen", async () => {
    stubResizeObserver();
    explorerServer();
    const inner = globalThis.fetch;
    const usage = vi.fn((path: string, init?: RequestInit) =>
      path.includes("/api/draft/dossier/discover")
        ? Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(payload([])) })
        : inner(path, init),
    );
    vi.stubGlobal("fetch", usage);
    await mountWithApp(ReaderScreen, {}, `/paper/${SYNC}`);
    await settle();
    const asked = () => usage.mock.calls.filter((call) => String(call[0]).includes("/api/draft/dossier/discover"));
    expect(asked()).toHaveLength(0);
    const tab = [...document.querySelectorAll<HTMLElement>('[role="tab"]')].find((found) => found.textContent?.trim() === "Usage");
    tab?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
    tab?.focus();
    await settle();
    expect(asked()).toHaveLength(1);
    expect(String(asked()[0]?.[0])).toContain(`paper=${SYNC}`);
  });
});
