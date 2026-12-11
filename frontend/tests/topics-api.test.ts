import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { asked, discover, getDraftUse, getTopicGraph } from "@/api/topics";

import { DATA, GRAPH, USE } from "./topics-fixture";

let fetcher: ReturnType<typeof vi.fn>;

function answering(body: unknown) {
  fetcher = vi.fn().mockResolvedValue({ ok: true, status: 200, json: () => Promise.resolve(body) });
  vi.stubGlobal("fetch", fetcher);
}

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

afterEach(() => vi.unstubAllGlobals());

describe("the topic routes", () => {
  it("repeat a list's key and leave out what was not given", () => {
    expect(asked("/x", {})).toBe("/x");
    expect(asked("/x", { why: ["a, b", "c"], origins: undefined, k: "2" })).toBe("/x?why=a%2C+b&why=c&k=2");
  });

  it("read the graph, with the Nodes choice when one is made", async () => {
    answering(GRAPH);
    expect(await getTopicGraph()).toEqual(GRAPH);
    expect(fetcher.mock.calls[0]![0]).toBe("/api/corpus/discover/graph");
    await getTopicGraph("seed");
    expect(fetcher.mock.calls[1]![0]).toBe("/api/corpus/discover/graph?origins=seed");
  });

  it("read a view of corpus discover through its generated validator", async () => {
    answering(DATA.why);
    expect(await discover({ why: ["digital twin", "anomaly detection"] })).toEqual(DATA.why);
    expect(fetcher.mock.calls[0]![0]).toBe("/api/corpus/discover?why=digital+twin&why=anomaly+detection");
    answering({ view: "why" });
    await expect(discover({})).rejects.toThrow("refused: shape");
  });

  it("read the drafts' summary of the topics, and refuse another view", async () => {
    const payload = { verb: "draft dossier discover", command: "x", version: "1", view: "topics", group_by: "topic", filters: { paper: null, title: null, draft: null, topic: null, verdict: null, query: null, group_by: "topic" }, summary: { drafts: 0, papers: 0, kept: 0, rejected: 0, cited: 0, citations: 0 }, rows: USE, gaps: [], drafts_read: 1, truncated: false, total: USE.length, notes: [] };
    answering(payload);
    expect(await getDraftUse()).toEqual(USE);
    expect(fetcher.mock.calls[0]![0]).toBe("/api/draft/dossier/discover?topics=true");
    answering({ ...payload, view: "paper" });
    await expect(getDraftUse()).rejects.toThrow("shape: paper");
  });
});
