import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { getLedger, searchCorpus } from "@/api/corpus";
import type { RetrieveSearchPayload } from "@/api/generated/draft/retrieve/search";
import { isStale, useCorpusStore } from "@/stores/corpus";

import { ABSENT, answer, collections, COLLECTIONS, INTEROP, items, ledgerAnswer, OVERVIEW, pathsOf, ROWS, serving, summary } from "./corpus-data";

const LEDGER = "/api/corpus/ledger";

const SEARCH: RetrieveSearchPayload = {
  verb: "draft retrieve search",
  command: "draft retrieve search synchronisation --json",
  version: "7.7.9",
  query: "synchronisation",
  terms: ["synchronisation"],
  unit: "paper",
  collection: null,
  y_prev_truncated: false,
  missing_parsed: 0,
  without_sidecar: 0,
  results: [],
  chars: 300,
  logged: null,
  log_error: null,
  notes: [],
};

function refusing(status: number, reason: string, message: string) {
  return vi.fn(() => answer({ verb: "corpus ledger", command: "c", version: "v", refusal: { reason, message, exit_code: 3 }, notes: [] }, status));
}

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  window.location.hash = "";
  adoptToken(window);
});

describe("getLedger and searchCorpus", () => {
  it("send only the options given, as the CLI's, with the token", async () => {
    const fetcher = serving();
    vi.stubGlobal("fetch", fetcher);
    expect(await getLedger({})).toEqual(summary());
    expect(await getLedger({ list: true, status: "parsed", collection: "twins" })).toEqual(items("parsed", "twins"));
    await getLedger({ list: true, status: null, collection: null });
    await getLedger({ collections: true });
    expect(pathsOf(fetcher)).toEqual([
      LEDGER,
      `${LEDGER}?list=true&status=parsed&collection=twins`,
      `${LEDGER}?list=true`,
      `${LEDGER}?collections=true`,
    ]);
    expect((fetcher.mock.calls[0] as unknown as [string, RequestInit])[1].headers).toEqual({ Authorization: "Bearer t" });
  });

  it("refuses a ledger body the generated validator rejects", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ ...items(null, null), rows: [{ citekey: 1 }] })));
    await expect(getLedger({ list: true })).rejects.toMatchObject({ code: "shape" });
  });

  it("asks the search route for a query, its size and a collection", async () => {
    const fetcher = vi.fn(() => answer(SEARCH));
    vi.stubGlobal("fetch", fetcher);
    expect(await searchCorpus({ q: "a b", k: 5, chars: 300, collection: "twins" })).toEqual(SEARCH);
    await searchCorpus({ q: "a", k: 1, chars: 300, collection: null });
    expect(pathsOf(fetcher)).toEqual([
      "/api/draft/retrieve/search?q=a+b&k=5&chars=300&collection=twins",
      "/api/draft/retrieve/search?q=a&k=1&chars=300",
    ]);
  });

  it("refuses a search body the generated validator rejects", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ ...SEARCH, terms: "x" })));
    await expect(searchCorpus({ q: "a", k: 1, chars: 300, collection: null })).rejects.toMatchObject({ code: "shape" });
  });
});

describe("the corpus store", () => {
  it("asks for the summary, then the list, and shows the rows", async () => {
    const fetcher = serving();
    vi.stubGlobal("fetch", fetcher);
    const corpus = useCorpusStore();
    expect(corpus.view).toBe("loading");
    const loading = corpus.load();
    expect(corpus.view).toBe("loading");
    await loading;
    expect(pathsOf(fetcher)).toEqual([LEDGER, `${LEDGER}?list=true`]);
    expect(corpus.view).toBe("ready");
    expect(corpus.rows.map((found) => found.citekey)).toEqual(ROWS.map((found) => found.citekey));
    expect(corpus.summary?.counts.parsed).toBe(3);
    expect(corpus.count).toBe("5 papers");
  });

  it("shows the core's words when there is no ledger, and asks for no list", async () => {
    const fetcher = serving({ absent: true });
    vi.stubGlobal("fetch", fetcher);
    const corpus = useCorpusStore();
    await corpus.load();
    expect(corpus.view).toBe("no_ledger");
    expect(corpus.absent).toBe(ABSENT.message);
    expect(corpus.count).toBe("");
    expect(pathsOf(fetcher)).toEqual([LEDGER]);
  });

  it("shows the no-ledger view when the ledger goes between the summary and the list", async () => {
    let asked = 0;
    vi.stubGlobal("fetch", vi.fn((path: string) => answer((asked += 1) === 1 ? ledgerAnswer(path) : ABSENT)));
    const corpus = useCorpusStore();
    await corpus.load();
    expect(corpus.view).toBe("no_ledger");
  });

  it("says an empty ledger is empty, and asks for no list", async () => {
    const fetcher = serving({ rows: [] });
    vi.stubGlobal("fetch", fetcher);
    const corpus = useCorpusStore();
    await corpus.load();
    expect(corpus.view).toBe("empty_ledger");
    expect(pathsOf(fetcher)).toEqual([LEDGER]);
  });

  it("asks the server for each filter change, and counts what it lists against the total", async () => {
    const fetcher = serving();
    vi.stubGlobal("fetch", fetcher);
    const corpus = useCorpusStore();
    await corpus.load();
    corpus.activate(3);
    corpus.remember(120);
    await corpus.setStatus("parsed");
    expect(corpus.count).toBe("3 of 5 papers");
    expect([corpus.active, corpus.scrollTop]).toEqual([0, 0]);
    await corpus.setCollection("twins.operations");
    expect(corpus.count).toBe("2 of 5 papers");
    await corpus.setStatus("parse_failed");
    expect(corpus.view).toBe("empty_list");
    await corpus.clearFilters();
    expect(corpus.view).toBe("ready");
    expect(pathsOf(fetcher).slice(2)).toEqual([
      `${LEDGER}?list=true&status=parsed`,
      `${LEDGER}?list=true&status=parsed&collection=twins.operations`,
      `${LEDGER}?list=true&status=parse_failed&collection=twins.operations`,
      `${LEDGER}?list=true`,
    ]);
    expect([corpus.status, corpus.collection]).toEqual([null, null]);
  });

  it("keeps the earlier rows while a filter's answer is on its way, and drops an answer overtaken by a later one", async () => {
    vi.stubGlobal("fetch", serving());
    const corpus = useCorpusStore();
    await corpus.load();
    let release: (value: unknown) => void = () => undefined;
    vi.stubGlobal("fetch", vi.fn(() => new Promise((done) => (release = done))));
    const slow = corpus.setStatus("parse_failed");
    expect([corpus.view, corpus.busy, corpus.rows.length]).toEqual(["ready", true, 5]);
    const held = release;
    vi.stubGlobal("fetch", serving());
    await corpus.setStatus("parsed");
    held(await answer(items("parse_failed", null)));
    await slow;
    expect(corpus.rows.map((found) => found.status)).toEqual(["parsed", "parsed", "parsed"]);
    expect(corpus.busy).toBe(false);
  });

  it("drops a load's answers, or its failure, once a filter change has overtaken it", async () => {
    const held: ((value: unknown) => void)[] = [];
    const failed: ((error: unknown) => void)[] = [];
    vi.stubGlobal("fetch", vi.fn(() => new Promise((done, fail) => (held.push(done), failed.push(fail)))));
    const corpus = useCorpusStore();
    const first = corpus.load();
    const second = corpus.load();
    vi.stubGlobal("fetch", serving());
    await corpus.setStatus("parsed");
    held[0]?.(await answer(ABSENT));
    failed[1]?.(new TypeError("network"));
    await Promise.all([first, second]);
    expect([corpus.view, corpus.state, corpus.absent, corpus.summary]).toEqual(["ready", "ready", null, null]);
    expect(corpus.count).toBe("");
    expect(corpus.statuses).toEqual([]);
  });

  it("counts nothing when the summary came but the list did not", async () => {
    let asked = 0;
    vi.stubGlobal("fetch", vi.fn((path: string) => ((asked += 1) === 1 ? answer(ledgerAnswer(path)) : Promise.reject(new TypeError("network")))));
    const corpus = useCorpusStore();
    await corpus.load();
    expect([corpus.view, corpus.count]).toEqual(["offline", ""]);
  });

  it("holds the core's words for a refusal, and tries again on retry", async () => {
    vi.stubGlobal("fetch", refusing(503, "unreadable_ledger", "content/ledger.sqlite is not a readable ledger"));
    const corpus = useCorpusStore();
    await corpus.load();
    expect(corpus.view).toBe("error");
    expect(corpus.problem).toBe("content/ledger.sqlite is not a readable ledger");
    vi.stubGlobal("fetch", serving());
    await corpus.retry();
    expect(corpus.view).toBe("ready");
    expect(corpus.problem).toBeNull();
  });

  it("calls a body the validator rejects, or an answer of the wrong view, a list it cannot read", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ view: "summary" })));
    const corpus = useCorpusStore();
    await corpus.load();
    expect(corpus.problem).toBe("The server sent a list this page cannot read.");
    vi.stubGlobal("fetch", vi.fn(() => answer(items(null, null))));
    await corpus.load();
    expect(corpus.problem).toBe("The server sent a list this page cannot read.");
    vi.stubGlobal("fetch", vi.fn(() => answer(summary())));
    await corpus.load();
    expect([corpus.view, corpus.problem]).toEqual(["error", "The server sent a list this page cannot read."]);
  });

  it("is offline with nothing to show when the server never answered, and stale with rows it showed before", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    const corpus = useCorpusStore();
    await corpus.load();
    expect(corpus.view).toBe("offline");
    expect(isStale(corpus, "connected")).toBe(false);
    vi.stubGlobal("fetch", serving());
    await corpus.load();
    expect(isStale(corpus, "connected")).toBe(false);
    expect(isStale(corpus, "offline")).toBe(true);
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    await corpus.setStatus("parsed");
    expect([corpus.view, corpus.state, corpus.rows.length]).toEqual(["ready", "offline", 5]);
    expect(isStale(corpus, "connected")).toBe(true);
  });

  it("loads the collections once, keeping the core's first line for when there are none", async () => {
    const fetcher = serving();
    vi.stubGlobal("fetch", fetcher);
    const corpus = useCorpusStore();
    await corpus.loadCollections();
    await corpus.loadCollections();
    expect(corpus.collections).toEqual(COLLECTIONS);
    expect(pathsOf(fetcher)).toEqual([`${LEDGER}?collections=true`]);
    setActivePinia(createPinia());
    vi.stubGlobal("fetch", serving({ entries: [] }));
    const none = useCorpusStore();
    await none.loadCollections();
    expect([none.collections, none.noCollections]).toEqual([[], "No collections recorded."]);
    setActivePinia(createPinia());
    vi.stubGlobal("fetch", vi.fn(() => answer({ ...collections([]), lines: [] })));
    const unworded = useCorpusStore();
    await unworded.loadCollections();
    expect(unworded.noCollections).toBe("");
  });

  it("leaves the collections unknown, to be asked for again, when they cannot load", async () => {
    const corpus = useCorpusStore();
    for (const fetcher of [serving({ absent: true }), vi.fn(() => Promise.reject(new TypeError("network"))), vi.fn(() => answer(summary()))]) {
      vi.stubGlobal("fetch", fetcher);
      await corpus.loadCollections();
      expect(corpus.collections).toBeNull();
    }
  });

  it("never names a status of its own: the summary's keys come from the server", async () => {
    vi.stubGlobal("fetch", serving({ rows: ROWS.filter((found) => found.citekey !== INTEROP) }));
    const corpus = useCorpusStore();
    await corpus.load();
    expect(corpus.statuses).toEqual([["parsed", 3], ["discovered", 1]]);
    expect(corpus.rows.some((found) => found.citekey === OVERVIEW)).toBe(true);
  });
});
