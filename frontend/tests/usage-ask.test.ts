import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getAnswer } from "@/api/usage";
import { useConsoleStore } from "@/stores/console";
import { createPinia, setActivePinia } from "pinia";
import { askOf, backTo, queryOf, USAGE_KEYS, type UsageAsk } from "@/usage/ask";

const FULL: UsageAsk = { paper: "sample_dt_sync_2023", draft: "dt-overview/survey", topic: "digital twin", verdict: "rejected", q: "drift", group: "draft", limit: 5 };

beforeEach(() => setActivePinia(createPinia()));
afterEach(() => vi.restoreAllMocks());

describe("the usage question in the URL", () => {
  it("round-trips a full ask through the query", () => {
    expect(askOf(queryOf(FULL, true))).toEqual(FULL);
    expect(queryOf(FULL, true)).toEqual({ paper: "sample_dt_sync_2023", draft: "dt-overview/survey", topic: "digital twin", verdict: "rejected", q: "drift", group: "draft", limit: "5", ask: "1" });
  });

  it("writes a blank form as ask=1 alone, and none of it when not shown", () => {
    expect(queryOf({ limit: 20 }, true)).toEqual({ ask: "1" });
    expect(queryOf({ limit: 20 }, false)).toEqual({});
  });

  it("reads a missing, bad or unknown value as no value", () => {
    expect(askOf({})).toEqual({ limit: 20 });
    expect(askOf({ limit: "0" }).limit).toBe(20);
    expect(askOf({ limit: "x" }).limit).toBe(20);
    expect(askOf({ limit: ["3"] }).limit).toBe(3);
    expect(askOf({ verdict: "maybe", group: "year", paper: "" })).toEqual({ limit: 20 });
    expect(askOf({ paper: [null] })).toEqual({ limit: 20 });
    expect(askOf({ paper: ["a", "b"] })).toEqual({ paper: "a", limit: 20 });
  });

  it("goes back to the usage results keeping only its own keys", () => {
    expect(USAGE_KEYS).toHaveLength(8);
    expect(backTo("paper=sample_dt_sync_2023&ask=1&x=/evil")).toEqual({ path: "/corpus/usage", query: { paper: "sample_dt_sync_2023", ask: "1" } });
  });
});

describe("getAnswer", () => {
  it("sends only the fields that are set, and logs without opening the console", async () => {
    const payload = { verb: "draft dossier discover", command: "python -m chitragupta.draft dossier discover --json", version: "9.9.0", rows: [] };
    const get = vi.spyOn(client, "getPayload").mockResolvedValue(payload as never);
    await getAnswer({ paper: "sample_dt_sync_2023", q: "drift", limit: 20 });
    expect(get.mock.calls[0]![0]).toBe("/api/draft/dossier/discover?paper=sample_dt_sync_2023&query=drift&limit=20");
    expect(useConsoleStore().entries).toHaveLength(1);
    await getAnswer({ verdict: "kept", group: "topic", draft: "a/b", topic: "x", limit: 3 });
    expect(get.mock.calls[1]![0]).toBe("/api/draft/dossier/discover?draft=a%2Fb&topic=x&verdict=kept&group_by=topic&limit=3");
  });
});
