import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { matchLine } from "@/corpus/labels";
import { DELAY } from "@/search/schedule";
import { useConsoleStore } from "@/stores/console";
import { useCorpusStore } from "@/stores/corpus";
import { MAX_K, SNIPPET_CHARS, sizeOf, useSearchStore } from "@/stores/search";

import { answer, HITS, pathsOf, ROWS, searchAnswer, serving } from "./corpus-data";

const SEARCH = "/api/draft/retrieve/search";

async function loaded(hits: Record<string, typeof HITS> = { synchronisation: HITS }) {
  const fetcher = serving({ hits });
  vi.stubGlobal("fetch", fetcher);
  const corpus = useCorpusStore();
  await corpus.load();
  return { fetcher, corpus, search: useSearchStore() };
}

async function typed(search: ReturnType<typeof useSearchStore>, text: string) {
  search.type(text);
  await vi.advanceTimersByTimeAsync(DELAY);
}

function searches(fetcher: Parameters<typeof pathsOf>[0]): string[] {
  return pathsOf(fetcher).filter((path) => path.startsWith(SEARCH));
}

beforeEach(() => {
  vi.useFakeTimers();
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  window.location.hash = "";
  adoptToken(window);
});

afterEach(() => vi.useRealTimers());

describe("sizeOf", () => {
  it("asks for every parsed paper, at least one and at most the route's bound", () => {
    expect([sizeOf(undefined), sizeOf(0), sizeOf(3), sizeOf(MAX_K + 1)]).toEqual([1, 1, 3, MAX_K]);
    expect(MAX_K).toBe(10_000);
  });
});

describe("the search store", () => {
  it("asks for every parsed paper with a 300-character snippet, and keeps the hits and terms", async () => {
    const { fetcher, search } = await loaded();
    expect([search.active, search.terms, search.count]).toEqual([false, [], ""]);
    await typed(search, "synchronisation");
    expect(searches(fetcher)).toEqual([`${SEARCH}?q=synchronisation&k=3&chars=${SNIPPET_CHARS}`]);
    expect(search.state).toBe("ready");
    expect(search.payload?.results.map((hit) => hit.citekey)).toEqual(HITS.map((hit) => hit.citekey));
    expect(search.terms).toEqual(["synchronisation"]);
    expect(search.count).toBe("2 papers match");
  });

  it("passes the collection filter to the search, and searches again when it changes", async () => {
    const { fetcher, corpus, search } = await loaded();
    await corpus.setCollection("twins");
    await typed(search, "synchronisation");
    search.refresh();
    await vi.advanceTimersByTimeAsync(DELAY);
    expect(searches(fetcher)).toEqual([`${SEARCH}?q=synchronisation&k=3&chars=300&collection=twins`, `${SEARCH}?q=synchronisation&k=3&chars=300&collection=twins`]);
  });

  it("searches nothing again on a filter change while no search is active", async () => {
    const { fetcher, search } = await loaded();
    search.refresh();
    await vi.advanceTimersByTimeAsync(DELAY);
    expect(searches(fetcher)).toEqual([]);
  });

  it("is busy while a request runs, keeping the previous result", async () => {
    const { search } = await loaded();
    await typed(search, "synchronisation");
    let release: (value: unknown) => void = () => undefined;
    vi.stubGlobal("fetch", vi.fn(() => new Promise((done) => (release = done))));
    await typed(search, "synchronisation twin");
    expect([search.busy, search.payload?.results.length]).toEqual([true, 2]);
    release(await answer(searchAnswer("synchronisation twin", HITS.slice(0, 1))));
    await vi.advanceTimersByTimeAsync(0);
    expect([search.busy, search.count]).toEqual([false, "1 paper matches"]);
  });

  it("snapshots the list's active row and scroll on the first character, and moves to the top on a result", async () => {
    const { corpus, search } = await loaded();
    corpus.activate(3);
    corpus.remember(160);
    search.type("s");
    expect(corpus.snapshot).toEqual({ active: 3, scrollTop: 160 });
    expect([corpus.active, corpus.scrollTop]).toEqual([3, 160]);
    search.type("sy");
    corpus.activate(1);
    expect(corpus.snapshot).toEqual({ active: 3, scrollTop: 160 });
    await typed(search, "synchronisation");
    expect([corpus.active, corpus.scrollTop]).toEqual([0, 0]);
  });

  it("restores the list on clear, dropping the result, the terms and the problem", async () => {
    const { corpus, search } = await loaded();
    corpus.activate(3);
    corpus.remember(160);
    await typed(search, "synchronisation");
    corpus.activate(1);
    search.clear();
    expect([search.query, search.active, search.payload, search.terms, search.state]).toEqual(["", false, null, [], "idle"]);
    expect([corpus.active, corpus.scrollTop, corpus.snapshot]).toEqual([3, 160, null]);
    expect(corpus.rows).toHaveLength(ROWS.length);
  });

  it("leaves the list where it is when a search clears that never began", async () => {
    const { corpus, search } = await loaded();
    corpus.activate(2);
    search.clear();
    expect([corpus.active, corpus.snapshot]).toEqual([2, null]);
  });

  it("restores the list when the text is deleted, and drops a result still on its way", async () => {
    const { fetcher, corpus, search } = await loaded();
    corpus.activate(2);
    search.type("synchronisation");
    await vi.advanceTimersByTimeAsync(DELAY - 1);
    search.type("  ");
    await vi.advanceTimersByTimeAsync(DELAY);
    expect(searches(fetcher)).toEqual([]);
    expect([search.active, corpus.active, corpus.snapshot]).toEqual([false, 2, null]);
    await typed(search, "synchronisation");
    search.type("");
    await vi.advanceTimersByTimeAsync(DELAY);
    expect([search.payload, search.state]).toEqual([null, "idle"]);
  });

  it("forgets the snapshot's place when a filter changes the list underneath a search", async () => {
    const { corpus, search } = await loaded();
    corpus.activate(3);
    corpus.remember(160);
    await typed(search, "synchronisation");
    await corpus.setCollection("twins");
    search.clear();
    expect([corpus.active, corpus.scrollTop]).toEqual([0, 0]);
  });

  it("holds the core's words for a refusal, and asks again on retry", async () => {
    const { search } = await loaded();
    const refusal = { verb: "draft retrieve search", command: "c", version: "v", refusal: { reason: "stale_ledger", message: "The ledger needs a sync.", exit_code: 1 }, notes: [] };
    vi.stubGlobal("fetch", vi.fn(() => answer(refusal, 409)));
    await typed(search, "synchronisation");
    expect([search.state, search.problem]).toEqual(["error", "The ledger needs a sync."]);
    vi.stubGlobal("fetch", serving({ hits: { synchronisation: HITS } }));
    search.retry();
    await vi.advanceTimersByTimeAsync(DELAY);
    expect([search.state, search.problem, search.count]).toEqual(["ready", null, "2 papers match"]);
    expect(useConsoleStore().entries.map((entry) => [entry.command ?? entry.title, entry.failed])).toEqual([
      ["draft retrieve search", true],
      ["draft retrieve search", false],
    ]);
    expect(useConsoleStore().last!.text).toContain("Query: synchronisation");
  });

  it("is offline when the server does not answer, keeping the last result", async () => {
    const { search } = await loaded();
    await typed(search, "synchronisation");
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    await typed(search, "synchronisation twin");
    expect([search.state, search.problem, search.payload?.results.length]).toEqual(["offline", null, 2]);
  });

  it("reads the ledger's summary once when no screen has, and asks for every parsed paper", async () => {
    const fetcher = serving({ hits: { synchronisation: HITS } });
    vi.stubGlobal("fetch", fetcher);
    const search = useSearchStore();
    await typed(search, "synchronisation");
    await typed(search, "synchronisation twin");
    expect(pathsOf(fetcher)).toEqual(["/api/corpus/ledger", `${SEARCH}?q=synchronisation&k=3&chars=300`, `${SEARCH}?q=synchronisation+twin&k=3&chars=300`]);
  });

  it("asks for one paper when the ledger's summary cannot be read", async () => {
    const fetcher = vi.fn((path: string) => (path.startsWith(SEARCH) ? answer(searchAnswer("twin")) : Promise.reject(new TypeError("network"))));
    const search = useSearchStore();
    vi.stubGlobal("fetch", fetcher);
    await typed(search, "twin");
    expect(pathsOf(fetcher)).toEqual(["/api/corpus/ledger", `${SEARCH}?q=twin&k=1&chars=300`]);
    expect(search.count).toBe("0 papers match");
  });

  it("asks for one paper when the project has no ledger", async () => {
    const fetcher = serving({ absent: true });
    vi.stubGlobal("fetch", fetcher);
    const search = useSearchStore();
    await typed(search, "twin");
    expect(searches(fetcher)[0]).toBe(`${SEARCH}?q=twin&k=1&chars=300`);
  });
});

describe("the search's words", () => {
  it("counts the papers that match", () => {
    expect([matchLine(0), matchLine(1), matchLine(12)]).toEqual(["0 papers match", "1 paper matches", "12 papers match"]);
  });
});
