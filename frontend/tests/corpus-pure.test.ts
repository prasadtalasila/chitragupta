import { describe, expect, it } from "vitest";

import type { LedgerRow } from "@/api/generated/corpus/ledger";
import type { SearchHit } from "@/api/generated/draft/retrieve/search";
import { estimate, LINE, PAD, SNIPPET_LINES, WIDE } from "@/corpus/estimate";
import { countLine, emptyListText, statusWord } from "@/corpus/labels";
import { detailOf, fromHit, fromLedger, headingOf } from "@/corpus/rows";

const OVERVIEW = "sample_dt_overview_2024";
const TITLE = "Digital Twins: Definitions, Distinctions, and a Short Taxonomy";

function ledgerRow(overrides: Partial<LedgerRow> = {}): LedgerRow {
  return {
    citekey: OVERVIEW,
    title: TITLE,
    authors: ["A. Author", "B. Builder"],
    status: "parsed",
    failure_kind: null,
    item_type: "article",
    year: 2024,
    doi: null,
    pdf_path: null,
    parsed_path: null,
    parse_error: null,
    last_synced: null,
    ...overrides,
  };
}

function hit(overrides: Partial<SearchHit> = {}): SearchHit {
  return { citekey: OVERVIEW, title: TITLE, score: 1.5, text: "a twin mirrors an asset", page: 1, passage_index: null, ...overrides };
}

describe("rows", () => {
  it("shows a ledger row's key, title, year and status, and no snippet", () => {
    expect(fromLedger(ledgerRow())).toEqual({ citekey: OVERVIEW, title: TITLE, year: "2024", status: "parsed", snippet: null });
  });

  it("keeps a year the ledger holds as text, and none when it holds none", () => {
    expect(fromLedger(ledgerRow({ year: "2024a" })).year).toBe("2024a");
    expect(fromLedger(ledgerRow({ year: null })).year).toBeNull();
  });

  it("shows a hit's snippet and the year of its ledger row, and no status", () => {
    expect(fromHit(hit(), ledgerRow())).toEqual({ citekey: OVERVIEW, title: TITLE, year: "2024", status: null, snippet: "a twin mirrors an asset" });
  });

  it("shows a hit with no ledger row without a year", () => {
    expect(fromHit(hit({ title: null })).year).toBeNull();
  });

  it("heads a row with its title, or its citekey alone for a null title", () => {
    expect(headingOf(fromLedger(ledgerRow()))).toBe(TITLE);
    expect(headingOf(fromLedger(ledgerRow({ title: null })))).toBe(OVERVIEW);
  });

  it("lists the key, the year and the status's word under the title", () => {
    expect(detailOf(fromLedger(ledgerRow()))).toBe(`${OVERVIEW} · 2024 · Parsed`);
    expect(detailOf(fromLedger(ledgerRow({ year: null, status: "no_pdf" })))).toBe(`${OVERVIEW} · No PDF`);
    expect(detailOf(fromHit(hit()))).toBe(OVERVIEW);
  });
});

describe("labels", () => {
  it.each([
    ["parsed", "Parsed"],
    ["no_pdf", "No PDF"],
    ["discovered", "Not yet parsed"],
    ["parse_failed", "Parse failed"],
    ["archived", "archived"],
  ])("words the status %s as %s", (status, word) => {
    expect(statusWord(status)).toBe(word);
  });

  it.each([
    [5, 5, "5 papers"],
    [1, 1, "1 paper"],
    [0, 0, "0 papers"],
    [2, 5, "2 of 5 papers"],
    [0, 1, "0 of 1 paper"],
  ])("counts %i shown of %i as %s", (shown, total, line) => {
    expect(countLine(shown, total)).toBe(line);
  });

  it("says which filter left the list empty, the collection first", () => {
    expect(emptyListText({ status: "parsed", collection: null })).toBe("No paper with this status.");
    expect(emptyListText({ status: "parsed", collection: "twins" })).toBe("No paper in this collection.");
    expect(emptyListText({ status: null, collection: "twins" })).toBe("No paper in this collection.");
  });
});

describe("estimate", () => {
  it("gives a row one line from the wide width and two below it", () => {
    const row = fromLedger(ledgerRow());
    expect(estimate(row, WIDE)).toBe(PAD + LINE);
    expect(estimate(row, WIDE - 1)).toBe(PAD + 2 * LINE);
  });

  it("adds the snippet's clamped lines while searching", () => {
    const row = fromHit(hit());
    expect(estimate(row, WIDE)).toBe(PAD + LINE * (1 + SNIPPET_LINES));
    expect(estimate(row, 200)).toBe(PAD + LINE * (2 + SNIPPET_LINES));
  });
});
