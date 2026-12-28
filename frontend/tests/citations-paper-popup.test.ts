import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as explorerApi from "@/api/explorer";
import type { CitationsPaper, YearRange } from "@/api/generated/corpus/citations";
import type { LedgerRow } from "@/api/generated/corpus/ledger";

import { last, paper, prepareGraph } from "./citations-canvas-fixture";
import { button, citationsAt, click, DATA, details, HOLM, OVERVIEW, refusal, serve, settled } from "./citations-fixture";
import { unmountAll } from "./helpers";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

const ROW: LedgerRow = {
  citekey: OVERVIEW,
  title: "Digital Twins",
  authors: ["A. Author"],
  status: "parsed",
  failure_kind: null,
  item_type: "article",
  year: "2024",
  doi: null,
  pdf_path: null,
  parsed_path: null,
  parse_error: null,
  last_synced: null,
  citable: true,
};

beforeEach(() => prepareGraph());
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

const names = () => [...details().querySelectorAll("button")].map((found) => found.textContent!.trim());
const popup = () => document.querySelector("[data-detail-popup]");
const estimate = () => details().querySelector("[data-estimated]")?.textContent;

async function open(id: string, { view = "graph", around = OVERVIEW, answer }: { view?: string; around?: string; answer?: CitationsPaper } = {}) {
  const server = serve();
  if (answer) server.paper.mockResolvedValue(answer);
  return { server, ...(await citationsAt(`/corpus/citations/${view}?sel=${id}${around && `&around=${around}`}`)) };
}

describe("a corpus paper's popup on the citation graph", () => {
  it("is the one All papers opens, with its links and its place on the graph", async () => {
    const read = vi.spyOn(explorerApi, "getPaperRow").mockResolvedValue(ROW);
    await open(OVERVIEW);
    expect(read).toHaveBeenCalledExactlyOnceWith(OVERVIEW);
    expect(names()).toEqual(["Open paper", "Remove from graph", "Ask agent", "Copy citekey", "Cites and cited by", "Open in table"]);
    expect([...details().querySelectorAll("dt")].slice(0, 3).map((found) => found.textContent)).toEqual(["Text", "Figures", "Cited in"]);
    expect(details().querySelector("[data-detail-summary]")).not.toBeNull();
    expect(details().querySelector("[data-byline]")).toBeNull();
    expect(details().textContent).toContain("Cited by count");
  });

  it("offers to add one that is not chosen", async () => {
    vi.spyOn(explorerApi, "getPaperRow").mockResolvedValue({ ...ROW, citekey: "sample_dt_factory_2022" });
    const answer = DATA.paper[OVERVIEW]!;
    await open("sample_dt_factory_2022", { answer: { ...answer, paper: { ...answer.paper, id: "sample_dt_factory_2022" } } });
    expect(names()[1]).toBe("Add to graph");
  });

  it("keeps what the network says, and Open paper, when the ledger does not answer", async () => {
    vi.spyOn(explorerApi, "getPaperRow").mockRejectedValue(refusal("locked", "The ledger is busy."));
    await open(OVERVIEW);
    expect(names()).toEqual(["Open paper", "Remove from graph", "Cites and cited by", "Open in table"]);
    expect(details().querySelector("[data-byline]")).not.toBeNull();
  });

  it("has nothing about the graph on the table", async () => {
    vi.spyOn(explorerApi, "getPaperRow").mockResolvedValue(ROW);
    await open(OVERVIEW, { view: "table", around: "" });
    expect(names()).toEqual(["Open paper", "Ask agent", "Copy citekey", "Cites and cited by", "Open in graph"]);
  });
});

describe("a paper outside the corpus", () => {
  it("keeps its own card, asks the ledger nothing, and joins the graph, which closes the popup", async () => {
    const read = vi.spyOn(explorerApi, "getPaperRow");
    const { citations } = await open(HOLM);
    expect(read).not.toHaveBeenCalled();
    expect(names()).toEqual(["Add to graph", "Cites and cited by", "Open in table"]);
    await click(button("Add to graph", details()));
    expect([popup(), citations.settings.around]).toEqual([null, [OVERVIEW, HOLM]]);
    expect(paper(HOLM).hasClass("chosen-2")).toBe(true);
    last().getElementById(`p:${HOLM}`).emit("tap");
    await settled();
    await click(button("Remove from graph", details()));
    expect([popup(), citations.settings.around]).toEqual([null, [OVERVIEW]]);
  });
});

describe("a paper that is not shown", () => {
  const hidden = () => details().querySelector("[data-hidden]")?.textContent;

  it("is said not to be on the graph, or not in the table and why", async () => {
    await open("sample_ml_anomaly_2023");
    expect(hidden()).toBe("This paper is not on the graph.");
    unmountAll();
    await open("sample_ml_anomaly_2023", { view: "table" });
    expect(hidden()).toBe("This paper is not around your choice, or a filter hides it.");
    unmountAll();
    await open(OVERVIEW, { view: "table" });
    expect(hidden()).toBeUndefined();
  });
});

describe("an estimated year in the popup", () => {
  it.each<[YearRange, string]>([
    [{ year: 2017, after: 2011, before: 2022 }, "it cites a paper from 2011 and is first cited in 2022"],
    [{ year: 2011, after: 2011, before: null }, "it cites a paper from 2011"],
    [{ year: 2022, after: null, before: 2022 }, "it is first cited in 2022"],
  ])("says where %o comes from", async (estimated_year, from) => {
    await open(OVERVIEW, { answer: { ...DATA.paper[OVERVIEW]!, estimated_year } });
    expect(estimate()).toBe(`About ${estimated_year.year}, estimated: ${from}. Your bibliography has no year for it.`);
  });

  it("does not blame your bibliography for a paper outside it, and is not there for a known year", async () => {
    await open(HOLM, { answer: { ...DATA.paper[HOLM]!, estimated_year: { year: 2011, after: 2011, before: null } } });
    expect(estimate()).toBe("About 2011, estimated: it cites a paper from 2011. The network has no year for it.");
    unmountAll();
    await open(HOLM);
    expect(estimate()).toBeUndefined();
  });
});
