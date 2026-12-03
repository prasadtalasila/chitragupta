import { describe, expect, it } from "vitest";

import { emptyQuery, parseQuery, rowsKey, toQuery } from "@/explorer/query";
import { screenOf, SCREENS } from "@/shell/screens";

const OVERVIEW = "sample_dt_overview_2024";

describe("the explorer's query", () => {
  it("reads every key and writes it back in one fixed order", () => {
    const state = parseQuery({ sel: OVERVIEW, desc: "1", sort: "year", collection: "twins", status: "parsed", author: "C. Chen", in: "title", q: "twin" });
    expect(state).toEqual({ q: "twin", in: "title", author: "C. Chen", status: "parsed", collection: "twins", sort: "year", desc: true, sel: OVERVIEW });
    expect(Object.keys(toQuery(state))).toEqual(["q", "in", "author", "status", "collection", "sort", "desc", "sel"]);
    expect(parseQuery(toQuery(state) as Record<string, string>)).toEqual(state);
  });

  it("leaves the defaults out, so one state has one URL", () => {
    expect(toQuery(emptyQuery())).toEqual({});
    expect(toQuery(parseQuery({ q: "twin", sort: "match", in: "all" }))).toEqual({ q: "twin" });
    expect(toQuery(parseQuery({ sort: "citekey" }))).toEqual({});
    expect(toQuery(parseQuery({ sort: "match" }))).toEqual({ sort: "match" });
  });

  it("sorts by match with a query and by citekey without", () => {
    expect(parseQuery({ q: "twin" }).sort).toBe("match");
    expect(parseQuery({ q: "  " }).sort).toBe("citekey");
    expect(parseQuery({}).sort).toBe("citekey");
  });

  it("falls back to the defaults for unknown keys and bad values", () => {
    expect(parseQuery({ in: "abstract", sort: "pages", desc: "yes", unknown: "x", q: ["", "b"], status: null, author: "" })).toEqual(emptyQuery());
    expect(parseQuery({ q: ["twin", "x"] }).q).toBe("twin");
  });

  it("keys the rows on everything but the selection", () => {
    const state = parseQuery({ q: "twin", sel: OVERVIEW });
    expect(rowsKey(state)).toBe("q=twin");
    expect(rowsKey({ ...state, sel: null })).toBe(rowsKey(state));
    expect(rowsKey({ ...state, desc: true })).toBe("q=twin&desc=1");
  });
});

describe("the screens", () => {
  it("ends every screen's tabs with the Agent", () => {
    for (const spec of Object.values(SCREENS)) expect(spec.tabs.at(-1)).toBe("agent");
    expect(SCREENS.workspace.tabs).toEqual(["corpus", "paper", "agent"]);
    expect(SCREENS.explorer.tabs).toEqual(["home", "corpus", "agent"]);
  });

  it("reads a route's screen, the workspace when it names none", () => {
    expect(screenOf({ screen: "reader" })).toBe("reader");
    expect(screenOf({ screen: "elsewhere" })).toBe("workspace");
    expect(screenOf(null)).toBe("workspace");
  });
});
