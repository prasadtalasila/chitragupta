import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

import * as client from "@/api/client";
import { useConsoleStore } from "@/stores/console";
import { useQueryStore } from "@/stores/query";
import { useQuerySummaryStore } from "@/stores/querySummary";

import { answer } from "./corpus-data";
import { NO_INDEX, OVERVIEW, queryRun, queryServer, sent, SYNC, WORDS } from "./query-data";

const URL = { q: "stale twin", mode: "keyword", collection: null, tab: "new", saved: null } as const;

beforeEach(() => {
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  setActivePinia(createPinia());
});

describe("the query store", () => {
  it("asks for the query and its mode, and writes one line to the console without opening it", async () => {
    const fetcher = queryServer();
    const store = useQueryStore();
    await store.run({ ...URL, mode: "semantic" });
    expect(sent(fetcher, "run")).toEqual(["/api/draft/query/run?q=stale+twin&semantic=true"]);
    expect([store.state, store.result?.mode]).toEqual(["ready", "semantic"]);
    expect(useConsoleStore().last?.text).toBe("2 papers, 3 passages");
  });

  it("drops a slower first answer once a second was asked", async () => {
    let first!: (value: unknown) => void;
    queryServer({ run: (url) => (url.searchParams.get("q") === "slow" ? new Promise((done) => (first = done)) : answer(queryRun({ query: "fast" }))) });
    const store = useQueryStore();
    const slow = store.run({ ...URL, q: "slow" });
    await store.run({ ...URL, q: "fast" });
    first(await answer(queryRun({ query: "slow" })));
    await slow;
    expect(store.result?.query).toBe("fast");
  });

  it("drops a slower failure too", async () => {
    let first!: (reason: Error) => void;
    queryServer({ run: (url) => (url.searchParams.get("q") === "slow" ? new Promise((_, fail) => (first = fail)) : answer(queryRun())) });
    const store = useQueryStore();
    const slow = store.run({ ...URL, q: "slow" });
    await store.run(URL);
    first(new TypeError("network"));
    await slow;
    expect(store.state).toBe("ready");
  });

  it("says why a query failed, and tells a refusal from silence", async () => {
    queryServer({ run: () => answer({ refusal: { reason: "not_found", message: NO_INDEX, exit_code: 1 } }, 404) });
    const store = useQueryStore();
    await store.run(URL);
    expect([store.state, store.problem, store.result]).toEqual(["error", NO_INDEX, null]);
    queryServer({ run: () => Promise.reject(new TypeError("network")) });
    await store.run(URL);
    expect([store.state, store.problem]).toEqual(["offline", null]);
  });

  it("has no summary while there is no result", () => {
    expect(useQuerySummaryStore().told).toBeNull();
  });

  it("goes back to nothing for a blank query", async () => {
    const fetcher = queryServer();
    const store = useQueryStore();
    await store.run(URL);
    await store.run({ ...URL, q: "  " });
    expect([store.state, store.result]).toEqual(["idle", null]);
    expect(sent(fetcher, "run")).toHaveLength(1);
  });

  it("chooses the ticked passages, or every one shown when none is, and forgets the ticks on a new query", async () => {
    queryServer();
    const store = useQueryStore();
    expect(store.chosenRefs()).toEqual([]);
    await store.run(URL);
    expect(store.chosenRefs().map((ref) => ref.citekey)).toEqual([SYNC, SYNC, OVERVIEW]);
    store.toggle(3);
    store.toggle(1);
    store.toggle(1);
    expect(store.chosenRefs()).toEqual([{ citekey: OVERVIEW, kind: "passage", index: 13, digest: "3".repeat(64) }]);
    await store.run(URL);
    expect(store.ticked.size).toBe(0);
  });

  it("holds whether semantic search works, and why not", async () => {
    queryServer({ state: () => answer({ available: false, reason: NO_INDEX, summary_words: WORDS }) });
    const store = useQueryStore();
    await store.loadSemantic();
    expect(store.semantic).toEqual({ available: false, reason: NO_INDEX });
    expect(store.lengths).toEqual(WORDS);
    queryServer({ state: () => Promise.reject(new TypeError("network")) });
    await store.loadSemantic();
    expect(store.semantic).toEqual({ available: false, reason: "The server is not answering." });
  });
});
