import { describe, expect, it } from "vitest";

import { ariaSort, COLUMNS, countLine, nextSort } from "@/explorer/columns";
import { citedIn, figuresLine, parseLine, summaryOf } from "@/explorer/lines";

import { ROWS } from "./corpus-data";

const YEAR = COLUMNS[3]!;

function line<T>(state: string, payload: T | null = null, problem: string | null = null) {
  return { state, payload, problem } as never;
}

describe("the columns", () => {
  it("shows each cell from the row, the citekey for a missing title, blank for a missing year", () => {
    const factory = ROWS[2]!;
    expect(COLUMNS.map((column) => column.cell(factory))).toEqual(["sample_dt_factory_2022", "sample_dt_factory_2022", "E. Eriksen", "2022", "Parsed"]);
    expect(YEAR.cell({ ...factory, year: null })).toBe("");
  });

  it("says each header's sort and reverses on a second click", () => {
    expect(ariaSort(YEAR, "year", false)).toBe("ascending");
    expect(ariaSort(YEAR, "year", true)).toBe("descending");
    expect(ariaSort(YEAR, "match", false)).toBe("none");
    expect(nextSort(YEAR, "match", true)).toEqual({ sort: "year", desc: false });
    expect(nextSort(YEAR, "year", false)).toEqual({ sort: "year", desc: true });
  });

  it("counts the rows against the ledger's total, with the sort's name", () => {
    expect(countLine(12, 412, "match")).toBe("12 of 412 · sorted by match");
    expect(countLine(5, 5, "citekey")).toBe("5 · sorted by citekey");
    expect(countLine(5, null, "year")).toBe("5 · sorted by year");
  });
});

describe("the detail lines", () => {
  it("says a parsed paper's source and passage count, and an unparsed one's status", () => {
    const ready = { state: "ready", payload: { source: "docling", passages: [{}, {}] }, problem: null } as never;
    expect(parseLine("parsed", ready)).toBe("parsed · docling · 2 passages");
    expect(parseLine("parsed", { state: "ready", payload: { source: null, passages: [{}] }, problem: null } as never)).toBe("parsed · no source · 1 passage");
    expect(parseLine("no_pdf", undefined)).toBe("No PDF");
    expect(parseLine("parsed", undefined)).toBe("Loading…");
    expect(parseLine("parsed", { state: "offline", payload: null, problem: null } as never)).toBe("This cannot load while the server is not answering.");
    expect(parseLine("parsed", { state: "error", payload: null, problem: "gone" } as never)).toBe("gone");
  });

  it("counts the figures, or gives the core's reason there is no index", () => {
    expect(figuresLine(line("ready", { figures: [{}], reason: null }))).toBe("1 figure");
    expect(figuresLine(line("ready", { figures: [{}, {}, {}, {}], reason: null }))).toBe("4 figures");
    expect(figuresLine(line("ready", { figures: null, reason: "no figure index for x" }))).toBe("no figure index for x");
    expect(figuresLine(line("ready", { figures: null, reason: null }))).toBe("No figure index");
    expect(figuresLine(line("loading"))).toBe("Loading…");
    expect(figuresLine(line("idle"))).toBe("Loading…");
    expect(figuresLine(line("error", null, "refused"))).toBe("refused");
  });

  it("heads a summary by its source, and says why there is none", () => {
    expect(summaryOf(line("ready", { source: "abstract", summary: "An abstract.", notes: [] }))).toEqual({ heading: "Abstract", text: "An abstract." });
    expect(summaryOf(line("ready", { source: "human", summary: "A TL;DR.", notes: [] }))).toEqual({ heading: "Summary", text: "A TL;DR." });
    expect(summaryOf(line("ready", { source: "other", summary: "Text.", notes: [] }))).toEqual({ heading: "other", text: "Text." });
    expect(summaryOf(line("ready", { source: "none", summary: null, notes: ["a note"] }))).toEqual({ heading: null, text: "a note" });
    expect(summaryOf(line("ready", { source: "none", summary: null, notes: [] })).text).toBe("No abstract, and no summary recorded.");
    expect(summaryOf(line("ready", { source: "unknown", summary: null, notes: [] })).text).toContain("parsed with Docling");
    expect(summaryOf(undefined)).toEqual({ heading: null, text: "Loading…" });
  });
});

describe("the drafts that cite a paper", () => {
  const cites = (draft: string, count = 1) => ({ draft, citations: Array(count).fill({}) });

  it("names each draft once, and not one that only keeps the paper", () => {
    expect(citedIn(line("ready", { rows: [cites("a", 2), cites("a"), cites("b", 0)], truncated: false }))).toEqual({ drafts: ["a"], text: null });
  });

  it("says when there is none, when the answer was cut short, and why it is not there", () => {
    expect(citedIn(line("ready", { rows: [cites("b", 0)], truncated: false }))).toEqual({ drafts: [], text: "No draft" });
    expect(citedIn(line("ready", { rows: [cites("a")], truncated: true }))).toEqual({ drafts: ["a"], text: "and perhaps more: see Usage" });
    expect(citedIn(line("ready", { rows: [cites("b", 0)], truncated: true })).text).toBe("None in the first 100 uses: see Usage");
    expect(citedIn(undefined)).toEqual({ drafts: [], text: "Loading…" });
  });
});
