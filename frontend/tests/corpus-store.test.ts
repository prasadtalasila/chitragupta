import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { getLedger, searchCorpus } from "@/api/corpus";
import type { RetrieveSearchPayload } from "@/api/generated/draft/retrieve/search";
import { useCorpusStore } from "@/stores/corpus";

import { answer, items, pathsOf, serving, summary } from "./corpus-data";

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
    expect(await getLedger({ list: true })).toEqual(items(null, null));
    await getLedger({ collections: true });
    expect(pathsOf(fetcher)).toEqual([LEDGER, `${LEDGER}?list=true`, `${LEDGER}?collections=true`]);
    expect((fetcher.mock.calls[0] as unknown as [string, RequestInit])[1].headers).toEqual({ Authorization: "Bearer t" });
  });

  it("refuses a ledger body the generated validator rejects", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ ...items(null, null), rows: [{ citekey: 1 }] })));
    await expect(getLedger({ list: true })).rejects.toMatchObject({ code: "shape" });
  });

  it("asks the search route for a query and its size", async () => {
    const fetcher = vi.fn(() => answer(SEARCH));
    vi.stubGlobal("fetch", fetcher);
    expect(await searchCorpus({ q: "a b", k: 5, chars: 300 })).toEqual(SEARCH);
    expect(pathsOf(fetcher)).toEqual(["/api/draft/retrieve/search?q=a+b&k=5&chars=300"]);
  });

  it("refuses a search body the generated validator rejects", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ ...SEARCH, terms: "x" })));
    await expect(searchCorpus({ q: "a", k: 1, chars: 300 })).rejects.toMatchObject({ code: "shape" });
  });
});

describe("the corpus store", () => {
  it("reads the summary once, and again after it is forgotten", async () => {
    const fetcher = serving();
    vi.stubGlobal("fetch", fetcher);
    const corpus = useCorpusStore();
    await corpus.loadSummary();
    await corpus.loadSummary();
    expect(corpus.summary?.counts.parsed).toBe(summary().counts.parsed);
    corpus.forget();
    expect(corpus.summary).toBeNull();
    await corpus.loadSummary();
    expect(pathsOf(fetcher)).toEqual([LEDGER, LEDGER]);
  });

  it("leaves the summary unknown when there is no ledger or the server does not answer", async () => {
    const corpus = useCorpusStore();
    for (const fetcher of [serving({ absent: true }), vi.fn(() => Promise.reject(new TypeError("network")))]) {
      vi.stubGlobal("fetch", fetcher);
      await corpus.loadSummary();
      expect(corpus.summary).toBeNull();
    }
  });
});
