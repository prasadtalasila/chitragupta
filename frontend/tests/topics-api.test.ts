import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { asked, discover, getTopicGraph } from "@/api/topics";

import { DATA, GRAPH } from "./topics-fixture";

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
});
