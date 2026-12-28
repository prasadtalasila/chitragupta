import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { linkedOf, offersFrom, said, startsOf } from "@/citations/around";

import { prepareGraph, scroller } from "./citations-canvas-fixture";
import { ANOMALY, button, citationsAt, click, DATA, HOLM, OVERVIEW, POSTERS, rows, serve, settled, view } from "./citations-fixture";
import { chips, clears, filtersButton, named, openPanel, panel, press, status, toolbar, type } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

beforeEach(() => prepareGraph());
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

const { one, alone } = DATA.around;
const message = () => document.querySelector("[data-graph-message]")?.querySelector("h3")?.textContent;
const around = () => [...document.querySelectorAll("[data-around]")].map((chip) => chip.textContent!.trim());
const box = () => document.querySelector<HTMLInputElement>('[role="combobox"][aria-label^="Around"]')!;
const slider = () => named("How many papers to draw");

async function graph(query = `?around=${OVERVIEW}`, answer?: Parameters<typeof serve>[0], width = 1440) {
  const server = serve(answer);
  return { server, ...(await citationsAt(`/corpus/citations/graph${query}`, width)) };
}

const answering = (own: Partial<CitationsNetwork>) => (ask: { around?: unknown }) => Promise.resolve(ask.around ? { ...one, ...own } : DATA.whole);

describe("what the box and the start of the citation graph offer", () => {
  const linked = linkedOf(DATA.whole);

  it("are the papers by their links in the whole network, the most first", () => {
    expect(linked.slice(0, 2).map((each) => [each.paper.id, each.links])).toEqual([[OVERVIEW, 9], ["sample_std_interop_2021", 7]]);
    expect(linkedOf({ ...DATA.whole, edges: [{ citing: HOLM, cited: HOLM }] }).every((each) => each.links === 0)).toBe(true);
    expect([said(1), said(2)]).toEqual(["1 link", "2 links"]);
  });

  it("match every word typed in the citekey, the title or an author, and leave out what is chosen", () => {
    expect(offersFrom(linked, [])("holm shadow")).toEqual([{ id: HOLM, name: "Holm 2017", note: "Shadow Models for Machines (made-up paper) · 4 links" }]);
    expect(offersFrom(linked, [HOLM])("holm shadow")).toEqual([]);
    expect(offersFrom(linked, [])("DT_OVERVIEW").map((each) => each.id)).toEqual([OVERVIEW]);
    const untitled = linkedOf({ ...DATA.whole, papers: [{ ...DATA.whole.papers[0]!, title: null }], edges: [] });
    expect(offersFrom(untitled, [])("holm")[0]!.note).toBe("0 links");
  });

  it("start with at most eight corpus papers that have a link", () => {
    expect(startsOf(linked).map((each) => each.paper.id)).not.toContain(ANOMALY);
    expect(startsOf(linked).every((each) => each.paper.kind === "corpus")).toBe(true);
    expect(startsOf(Array.from({ length: 20 }, () => linked[0]!))).toHaveLength(8);
  });
});

describe("the citation graph before a paper is chosen", () => {
  it("asks for one, and offers the most linked with their links", async () => {
    const { citations } = await graph("");
    expect(document.querySelector("#citations-start")!.textContent).toBe("Choose a paper to draw its citations");
    const starts = [...document.querySelectorAll("[data-citations-start] li button")] as HTMLElement[];
    expect(starts.map((each) => each.textContent)).toContain(`${OVERVIEW} 9 links`);
    expect(toolbar()).toBeNull();
    await click(starts[0]!);
    expect(citations.settings.around).toEqual([OVERVIEW]);
    expect(around()).toEqual([OVERVIEW]);
    expect(scroller()).not.toBeNull();
  });

  it("offers a paper without a title by its name", async () => {
    await graph("", () => Promise.resolve({ ...DATA.whole, papers: DATA.whole.papers.map((paper) => ({ ...paper, title: null })) }));
    expect(document.querySelector("[data-citations-start] li button")!.hasAttribute("title")).toBe(false);
  });

  it("has no list of starts for a network where no corpus paper is linked", async () => {
    await graph("", () => Promise.resolve({ ...DATA.whole, edges: [] }));
    expect(document.querySelectorAll("[data-citations-start] li")).toHaveLength(0);
    expect(document.querySelector("[data-citations-start] h4")).toBeNull();
  });

  it("is where the graph goes back to when the last chip is removed", async () => {
    const { router } = await graph(`?around=${OVERVIEW}&around=${HOLM}`);
    expect(around()).toEqual([OVERVIEW, "Holm 2017"]);
    await click(named("Remove Holm 2017"));
    await click(named(`Remove ${OVERVIEW}`));
    expect(document.querySelector("[data-citations-start]")).not.toBeNull();
    expect(router.currentRoute.value.query).toEqual({});
  });

  it("takes a paper typed into the box", async () => {
    const { citations } = await graph("");
    type(box(), "holm");
    await settled();
    await press(box(), "Enter");
    expect(citations.settings.around).toEqual([HOLM]);
  });
});

describe("the citation graph's toolbar", () => {
  it("has the two directions, Filters, Names and the slider, and neither the search box nor the presets", async () => {
    const { citations, server } = await graph(undefined, answering({ around: { ...one.around!, total: 137 } }));
    expect([...toolbar().querySelectorAll("button")].map((each) => each.textContent!.trim())).toEqual(["Cited by", "Cites", "Filters", "Names"]);
    expect(toolbar().textContent).toContain(`${one.papers.length} of 137 papers`);
    slider().value = "140";
    slider().dispatchEvent(new Event("change"));
    await settled();
    expect(citations.settings.many).toBeNull();
    expect(server.asks().at(-1)).toMatchObject({ limit: undefined });
  });

  it("turns one direction off, but not the last, and says so", async () => {
    const { citations } = await graph();
    const [citedBy, cites] = [button("Cited by"), button("Cites")];
    await click(cites);
    expect([citations.settings.direction, cites.getAttribute("aria-pressed"), named("Cites: fewest links").disabled]).toEqual(["cited-by", "false", true]);
    await click(citedBy);
    expect(citedBy.getAttribute("aria-pressed")).toBe("true");
    expect(toolbar().textContent).toContain("One of the two stays on.");
    await click(cites);
    expect(toolbar().textContent).not.toContain("One of the two stays on.");
  });

  it("takes a least number of links for each direction, and makes one of what is no number", async () => {
    const { citations } = await graph();
    const least = named("Cited by: fewest links");
    for (const [typed, taken] of [["3", 3], ["", 1], ["-4", 1], ["2.6", 3]] as const) {
      least.value = typed;
      least.dispatchEvent(new Event("change"));
      await settled();
      expect([citations.settings.minCitedBy, least.value]).toEqual([taken, String(taken)]);
    }
    const cites = named("Cites: fewest links");
    cites.value = "2";
    cites.dispatchEvent(new Event("change"));
    await settled();
    expect(clears()).toHaveLength(1);
    await click(clears()[0]!);
    expect([citations.settings.minCites, citations.settings.minCitedBy]).toEqual([1, 1]);
  });

  it("puts the directions in the panel on a phone", async () => {
    await graph(undefined, undefined, 390);
    expect(button("Cites", toolbar())).toBeUndefined();
    await openPanel();
    expect(button("Cites", panel()!)).toBeDefined();
  });

  it("counts in the panel the papers around the choice, which itself always stays", async () => {
    await graph(`?around=${OVERVIEW}&filter=work_type:review`);
    await openPanel();
    expect(panel()!.querySelector("[data-filters-total]")!.textContent).toBe("2 of 10 papers");
    expect(panel()!.textContent).toContain("The papers you chose always stay.");
    expect(panel()!.textContent).toContain("9 of 9");
    expect(chips()).toEqual(["Work type: review"]);
  });

  it("names the words the table brought, and drops them", async () => {
    const { citations } = await graph(`?around=${OVERVIEW}&find=twin`);
    const words = toolbar().querySelector<HTMLElement>("[data-found]")!;
    expect(words.textContent).toContain("Words: twin");
    await click(words);
    expect([citations.settings.find, toolbar().querySelector("[data-found]")]).toEqual(["", null]);
  });

  it("says how many papers without a year are left out", async () => {
    const undated = (count: number) => one.papers.map((paper, index) => (index > one.papers.length - 1 - count ? { ...paper, values: {} } : paper));
    await graph(undefined, answering({ papers: undated(1) }));
    expect(status().textContent).toContain("1 left out: no year, and no dated paper beside it");
    unmountAll();
    await graph(undefined, answering({ papers: undated(2) }));
    expect(status().textContent).toContain("2 left out: no year, and no dated paper beside them");
  });
});

describe("what the citation graph says instead of drawing", () => {
  it("a paper without links, with the table in its place", async () => {
    const { router } = await graph(`?around=${ANOMALY}`);
    expect(message()).toBe(`${ANOMALY} has no links in this network`);
    await click(button("See it in the table"));
    expect([router.currentRoute.value.path, router.currentRoute.value.query]).toEqual(["/corpus/citations/table", { around: ANOMALY }]);
    expect(rows()).toEqual([ANOMALY]);
  });

  it("several papers without links", async () => {
    const chosen = [ANOMALY, HOLM];
    await graph(`?around=${ANOMALY}&around=${HOLM}`, answering({ papers: DATA.whole.papers.filter((each) => chosen.includes(each.id)), edges: [], around: { ...alone.around!, chosen, links: { [ANOMALY]: 0, [HOLM]: 0 }, total: 2 } }));
    expect(message()).toBe(`${ANOMALY} and Holm 2017 have no links in this network`);
  });

  it("filters that match nothing, with Clear filters", async () => {
    await graph(`?around=${OVERVIEW}&filter=${POSTERS}`);
    expect(message()).toBe("No paper around your choice matches these filters");
    await click(document.querySelector<HTMLElement>("[data-graph-message] button")!);
    expect(message()).toBeUndefined();
    expect(scroller()).not.toBeNull();
    expect(document.activeElement).toBe(filtersButton());
  });

  it("a file without years or counts", async () => {
    for (const [gone, said] of [[["year"], "years"], [["cited_by_count"], "citation counts"], [["year", "cited_by_count"], "years or citation counts"]] as const) {
      await graph(undefined, answering({ fields: one.fields.filter((field) => !(gone as readonly string[]).includes(field.name)) }));
      expect(message()).toBe(`This network has no ${said}`);
      unmountAll();
    }
  });

  it("papers none of which has a year", async () => {
    await graph(undefined, answering({ papers: one.papers.map((paper) => ({ ...paper, values: { cited_by_count: 1 } })) }));
    expect(message()).toBe("None of these papers has a year");
  });

  it("papers that are gone from the network, named and taken out of the choice", async () => {
    const { citations } = await graph(`?around=gone&around=${OVERVIEW}`);
    const note = () => document.querySelector("[data-dropped]")!.textContent!.trim();
    expect(note()).toBe("gone is no longer in the network, and was taken out of your choice.");
    expect(around()).toEqual([OVERVIEW]);
    citations.dropped = ["a", "b"];
    await settled();
    expect(note()).toBe("a, b are no longer in the network, and were taken out of your choice.");
  });

  it("a refusal, with the graph before it left in place", async () => {
    const { citations, server } = await graph();
    server.network.mockRejectedValue(new Error("no"));
    citations.setFilter("gone", ["1"]);
    await settled();
    expect(button("Try again")).toBeDefined();
    expect(scroller()).not.toBeNull();
  });
});

describe("the table around a choice", () => {
  it("lists every paper around it, with the same chips and no limit, and the whole network without one", async () => {
    const server = serve();
    const { citations } = await citationsAt(`/corpus/citations/table?around=${OVERVIEW}&many=10`);
    expect(server.asks().at(-1)).toMatchObject({ around: [OVERVIEW] });
    expect(server.asks().at(-1)).not.toHaveProperty("limit");
    expect(rows()).toEqual(one.papers.map((paper) => paper.id));
    expect(around()).toEqual([OVERVIEW]);
    expect(status().textContent).toBe("10 of 10 papers");
    expect(button("Cites")).toBeDefined();
    await click(named(`Remove ${OVERVIEW}`));
    expect(citations.settings.around).toEqual([]);
    expect(rows()).toHaveLength(11);
    expect(view().textContent).not.toContain("links ≥");
  });
});
