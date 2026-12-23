import { describe, expect, it } from "vitest";

import { parseQueryUrl, queryOf, toQueryUrl } from "@/query/url";

describe("the Query page's address", () => {
  it("leaves out what is the default", () => {
    expect(toQueryUrl({ q: "", mode: "keyword", collection: null, tab: "new", saved: null })).toEqual({});
    expect(toQueryUrl({ q: "a b", mode: "semantic", collection: "twins", tab: "saved", saved: "x" })).toEqual({ q: "a b", mode: "semantic", collection: "twins", tab: "saved", saved: "x" });
  });

  it.each([
    [{}, { q: "", mode: "keyword", collection: null, tab: "new", saved: null }],
    [{ q: "a", mode: "semantic", collection: "twins", tab: "saved", saved: "x" }, { q: "a", mode: "semantic", collection: "twins", tab: "saved", saved: "x" }],
    [{ q: ["a", "b"], mode: "other", tab: ["saved"], saved: "" }, { q: "", mode: "keyword", collection: null, tab: "new", saved: null }],
  ])("reads %j", (query, state) => {
    expect(parseQueryUrl(query)).toEqual(state);
  });

  it("collapses the spaces of a typed query", () => {
    expect(queryOf("  asset \t models  ")).toBe("asset models");
  });
});
