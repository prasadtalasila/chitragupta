import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import type { PaperPayload } from "@/api/generated/api/paper";
import { getPaper } from "@/api/paper";
import { type Entry, isStale, KEPT, readerView, usePaperStore } from "@/stores/paper";

const OVERVIEW = "sample_dt_overview_2024";
const KEYS = [OVERVIEW, "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];

function paperOf(citekey: string, passages = 1): PaperPayload {
  return {
    citekey,
    title: "T",
    status: "parsed",
    source: passages ? "docling" : null,
    reason: passages ? null : "status is parse_failed -- no current parsed text",
    passages: Array.from({ length: passages }, (_, index) => ({ page: 1, label: "text", text: `p${index}`, quotable: true })),
  };
}

function answering(body: (path: string) => unknown, status = 200) {
  return vi.fn((path: string) =>
    Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body(path)) }),
  );
}

function keyOf(path: string): string {
  return new URL(path, "http://x").searchParams.get("citekey") ?? "";
}

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  window.location.hash = "";
  adoptToken(window);
});

describe("getPaper", () => {
  it("asks for the key as a query, byte for byte, with the token", async () => {
    const fetcher = answering((path) => paperOf(keyOf(path)));
    vi.stubGlobal("fetch", fetcher);
    expect(await getPaper("a:b+c/d e")).toEqual(paperOf("a:b+c/d e"));
    const [path, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(path).toBe("/api/paper?citekey=a%3Ab%2Bc%2Fd+e");
    expect(init.headers).toEqual({ Authorization: "Bearer t" });
  });

  it("refuses a body the generated validator rejects", async () => {
    vi.stubGlobal("fetch", answering(() => ({ ...paperOf(OVERVIEW), passages: [{ page: "4" }] })));
    await expect(getPaper(OVERVIEW)).rejects.toMatchObject({ code: "shape", detail: "/passages/0" });
  });
});

describe("the paper store", () => {
  it("loads a paper, then serves it again without a request", async () => {
    const fetcher = answering((path) => paperOf(keyOf(path)));
    vi.stubGlobal("fetch", fetcher);
    const paper = usePaperStore();
    const loading = paper.open(OVERVIEW);
    expect(paper.entries[OVERVIEW]?.state).toBe("loading");
    await loading;
    expect(paper.entries[OVERVIEW]).toEqual({ state: "ready", payload: paperOf(OVERVIEW), problem: null });
    await paper.open(OVERVIEW);
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("sends one request for a paper already loading", async () => {
    const fetcher = answering((path) => paperOf(keyOf(path)));
    vi.stubGlobal("fetch", fetcher);
    const paper = usePaperStore();
    await Promise.all([paper.open(OVERVIEW), paper.open(OVERVIEW), paper.retry(OVERVIEW)]);
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("keeps the last four papers and drops the oldest with its place and its shown short passages", async () => {
    vi.stubGlobal("fetch", answering((path) => paperOf(keyOf(path))));
    const paper = usePaperStore();
    for (const key of KEYS.slice(0, 4)) await paper.open(key);
    paper.select(OVERVIEW, 2);
    paper.remember(OVERVIEW, 300);
    paper.select(KEYS[1] as string, 1);
    paper.setShowShort(OVERVIEW, true);
    paper.setShowShort(KEYS[1] as string, true);
    paper.reveal(OVERVIEW, 3);
    paper.reveal(KEYS[1] as string, 1);
    await paper.open(OVERVIEW);
    await paper.open(KEYS[4] as string);
    expect(Object.keys(paper.entries).sort()).toEqual([OVERVIEW, ...KEYS.slice(2)].sort());
    expect(KEPT).toBe(4);
    expect(paper.selected).toEqual({ [OVERVIEW]: 2 });
    expect(paper.scrollTop).toEqual({ [OVERVIEW]: 300 });
    expect(paper.showShort).toEqual({ [OVERVIEW]: true });
    expect(paper.revealed).toEqual({ [OVERVIEW]: [3] });
  });

  it("drops an answer for a paper no longer kept", async () => {
    let release: (value: unknown) => void = () => undefined;
    const slow = new Promise((done) => (release = done));
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) =>
        keyOf(path) === OVERVIEW
          ? slow
          : Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(paperOf(keyOf(path))) }),
      ),
    );
    const paper = usePaperStore();
    const first = paper.open(OVERVIEW);
    for (const key of KEYS.slice(1)) await paper.open(key);
    release({ ok: true, status: 200, json: () => Promise.resolve(paperOf(OVERVIEW)) });
    await first;
    expect(paper.entries[OVERVIEW]).toBeUndefined();
  });

  it("holds the core's words for a refusal, and tries again on retry", async () => {
    const body = { refusal: { reason: "not_found", message: `${OVERVIEW} is not in the corpus`, exit_code: 1 } };
    vi.stubGlobal("fetch", answering(() => body, 404));
    const paper = usePaperStore();
    await paper.open(OVERVIEW);
    expect(paper.entries[OVERVIEW]).toEqual({ state: "error", payload: null, problem: `${OVERVIEW} is not in the corpus` });
    vi.stubGlobal("fetch", answering((path) => paperOf(keyOf(path))));
    await paper.open(OVERVIEW);
    expect(paper.entries[OVERVIEW]?.state).toBe("ready");
  });

  it("is offline when the server does not answer, keeping what it loaded earlier", async () => {
    vi.stubGlobal("fetch", answering((path) => paperOf(keyOf(path))));
    const paper = usePaperStore();
    await paper.open(OVERVIEW);
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    await paper.retry(OVERVIEW);
    expect(paper.entries[OVERVIEW]).toEqual({ state: "offline", payload: paperOf(OVERVIEW), problem: null });
    await paper.open(KEYS[1] as string);
    expect(paper.entries[KEYS[1] as string]).toEqual({ state: "offline", payload: null, problem: null });
  });
});

describe("readerView", () => {
  const entry = (state: Entry["state"], passages: number | null, problem: string | null = null): Entry => ({
    state,
    payload: passages === null ? null : paperOf(OVERVIEW, passages),
    problem,
  });

  it.each([
    [undefined, "loading"],
    [entry("loading", null), "loading"],
    [entry("loading", 2), "ready"],
    [entry("ready", 2), "ready"],
    [entry("ready", 0), "empty"],
    [entry("error", null, "no"), "error"],
    [entry("offline", null), "offline"],
    [entry("offline", 2), "ready"],
  ] as const)("shows %j as %s", (found, view) => {
    expect(readerView(found)).toBe(view);
  });

  it("calls a loaded paper stale while the server is not answering", () => {
    expect(isStale(entry("ready", 2), "offline")).toBe(true);
    expect(isStale(entry("offline", 2), "connected")).toBe(true);
    expect(isStale(entry("ready", 2), "connected")).toBe(false);
    expect(isStale(entry("offline", null), "offline")).toBe(false);
    expect(isStale(undefined, "offline")).toBe(false);
  });
});
