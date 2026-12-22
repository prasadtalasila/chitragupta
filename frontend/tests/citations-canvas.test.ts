import type cytoscape from "cytoscape";
import type { Core } from "cytoscape";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { useThemeStore } from "@/stores/theme";

import { ANOMALY, answerFor, button, citationsAt, click, DATA, details, goTo, HOLM, OVERVIEW, POSTERS, prepare, REVIEWS, row, rows, serve, settled, view } from "./citations-fixture";
import { press } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

const made = vi.hoisted(() => [] as Core[]);
const pane = vi.hoisted(() => ({ width: 800, height: 800 }));
const laid = vi.hoisted(() => ({ count: 0 }));

vi.mock("cytoscape", async (original) => {
  const { default: real } = await original<{ default: typeof cytoscape }>();
  return {
    default: ({ container, ...options }: cytoscape.CytoscapeOptions) => {
      const cy = real({ ...options, headless: true, styleEnabled: true });
      if (container === undefined) laid.count += 1;
      else {
        cy.width = (() => pane.width) as never;
        cy.height = (() => pane.height) as never;
        made.push(cy);
      }
      return cy;
    },
  };
});

const GRAPH = "/corpus/citations/graph";

beforeEach(() => {
  prepare();
  made.length = 0;
  laid.count = 0;
  Object.assign(pane, { width: 800, height: 800 });
});
afterEach(unmountAll);

const last = () => made.at(-1)!;
const paper = (id: string) => last().getElementById(`p:${id}`);
const drawn = () => last().nodes().filter((node) => node.style("display") !== "none").map((node) => node.data("paper") as string).sort();
const places = () => Object.fromEntries(last().nodes().map((node) => [node.id(), { ...node.position() }]));
const host = () => document.querySelector("[data-citation-canvas]") as HTMLElement;
const legend = () => [...document.querySelectorAll('[aria-label="Legend"] li')].map((item) => (item.querySelector("span:not([aria-hidden])") ?? item).textContent!.trim());
const idsOf = (network: CitationsNetwork) => network.papers.map((each) => each.id).sort();

async function graphAt(query = "", answer?: Parameters<typeof serve>[0]) {
  const server = serve(answer);
  return { ...(await citationsAt(`${GRAPH}${query}`)), server };
}

describe("the citation graph", () => {
  it("draws every paper and link in place of the table, with its legend and a name that counts them", async () => {
    await graphAt();
    expect(document.querySelector("[data-citation-table]")).toBeNull();
    expect(drawn()).toEqual(idsOf(DATA.whole));
    expect(last().edges()).toHaveLength(25);
    expect(legend()).toEqual(["in corpus", "outside", "retracted", "cites", "bigger = cited more"]);
    expect(host().getAttribute("role")).toBe("img");
    expect(host().tabIndex).toBe(0);
    expect(host().getAttribute("aria-label")).toContain("11 papers and 25 links");
    expect(host().getAttribute("aria-label")).toContain("The Table lists the same papers");
    expect(document.querySelector("#__________cytoscape_stylesheet")?.hasAttribute("hidden")).toBe(true);
  });

  it("leaves out of the legend what the file cannot tell", async () => {
    const fields = DATA.whole.fields.filter((field) => !["retracted", "cited_by_count"].includes(field.name));
    await graphAt("", () => Promise.resolve({ ...DATA.whole, fields }));
    expect(legend()).toEqual(["in corpus", "outside", "cites"]);
  });

  it("shows for a filter exactly the papers the table lists, moving none, laying out once and never fitting again", async () => {
    const { citations } = await graphAt();
    const before = places();
    const fitted = vi.spyOn(last(), "fit");
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(drawn()).toEqual(idsOf(DATA.reviews));
    expect(host().getAttribute("aria-label")).toContain(`${DATA.reviews.papers.length} papers and ${DATA.reviews.edges.length} links`);
    citations.clearFilters();
    await settled();
    expect(drawn()).toHaveLength(11);
    expect(places()).toEqual(before);
    expect([laid.count, fitted.mock.calls.length, made.length]).toEqual([1, 0, 1]);
  });

  it("keeps the old marks while a new answer is on its way", async () => {
    const { citations } = await graphAt("", (ask) => (ask.sort ? new Promise(() => {}) : Promise.resolve({ ...answerFor(ask) })));
    citations.setFilter("work_type", ["review"]);
    await settled();
    citations.sortBy("year", true);
    await settled();
    expect(drawn()).toEqual(idsOf(DATA.reviews));
  });

  it("selects on a click, so Details shows it and the rest dims, and lets go on empty space and on Esc", async () => {
    const { citations } = await graphAt();
    for (const release of [() => last().emit("tap"), () => press(host(), "Escape")]) {
      paper(HOLM).emit("tap");
      await settled();
      expect(citations.settings.sel).toBe(HOLM);
      expect(details().querySelector("h3")?.textContent).toContain("Shadow Models");
      expect(document.activeElement).toBe(host());
      expect([paper(HOLM), paper(OVERVIEW), paper(ANOMALY)].map((node) => node.classes().join(" "))).toEqual(["near selected", "near", "dim"]);
      await release();
      await settled();
      expect(citations.settings.sel).toBeNull();
      expect(last().elements(".dim")).toHaveLength(0);
    }
    last().edges()[0]!.emit("tap");
    expect(citations.settings.sel).toBeNull();
  });

  it("keeps the names and the links of the selected paper and its neighbours readable at any zoom", async () => {
    const { citations } = await graphAt(`?sel=${HOLM}`);
    const link = () => last().edges(".near")[0]!;
    for (const zoom of [0.1, 0.5, 2]) {
      last().zoom(zoom);
      expect(paper(OVERVIEW).numericStyle("font-size") * zoom).toBeGreaterThanOrEqual(9);
      expect(link().numericStyle("width") * zoom).toBeGreaterThanOrEqual(1);
    }
    last().zoom(0.1);
    citations.select(ANOMALY);
    await settled();
    expect(paper(ANOMALY).numericStyle("font-size")).toBe(90);
    expect(paper(OVERVIEW).numericStyle("font-size")).toBe(11);
  });

  it("previews the paper under the pointer, with its title", async () => {
    const { citations } = await graphAt();
    paper(HOLM).emit("mouseover");
    await settled();
    expect(host().title).toContain("Shadow Models for Machines");
    expect(paper(ANOMALY).hasClass("dim")).toBe(true);
    expect(citations.settings.sel).toBeNull();
    paper(HOLM).emit("mouseout");
    await settled();
    expect(host().hasAttribute("title")).toBe(false);
    expect(last().elements(".dim")).toHaveLength(0);
  });

  it("opens the reader on a double-click on a corpus paper, and not for an outside one", async () => {
    const { router } = await graphAt();
    paper(HOLM).emit("dbltap");
    await settled();
    expect(router.currentRoute.value.path).toBe(GRAPH);
    paper(OVERVIEW).emit("dbltap");
    await settled();
    expect(router.currentRoute.value.path).toBe(`/paper/${OVERVIEW}`);
  });

  it("keeps the filters, the paper, the zoom, the pan and every place over a visit to the table", async () => {
    await graphAt(`?filter=${REVIEWS}&sel=${HOLM}`);
    paper(OVERVIEW).position({ x: 7, y: 9 }).emit("dragfree");
    last().viewport({ zoom: 0.7, pan: { x: 12, y: 34 } });
    const before = places();
    const first = last();
    await goTo("citations-table");
    expect(first.destroyed()).toBe(true);
    expect(() => first.emit("resize")).not.toThrow();
    expect(rows().sort()).toEqual(idsOf(DATA.reviews));
    await goTo("citations-graph");
    expect(last()).not.toBe(first);
    expect(drawn()).toEqual(idsOf(DATA.reviews));
    expect([last().zoom(), last().pan()]).toEqual([0.7, { x: 12, y: 34 }]);
    expect(places()).toEqual(before);
    expect(laid.count).toBe(1);
  });

  it("draws a file read again anew, laying it out only when its papers or links changed", async () => {
    const { citations, server } = await graphAt();
    last().viewport({ zoom: 0.7, pan: { x: 12, y: 34 } });
    const before = places();
    const papers = DATA.whole.papers.map((each) => (each.id === HOLM ? { ...each, name: "Holm 2018" } : each));
    server.network.mockResolvedValue({ ...DATA.whole, papers });
    citations.checkAgain();
    await settled();
    expect(paper(HOLM).data("label")).toBe("Holm 2018");
    expect(places()).toEqual(before);
    expect([laid.count, last().zoom()]).toEqual([1, 0.7]);
    server.network.mockResolvedValue({ ...DATA.whole, edges: DATA.whole.edges.slice(5) });
    citations.checkAgain();
    await settled();
    expect(last().edges()).toHaveLength(20);
    expect(laid.count).toBe(2);
    expect(last().zoom()).not.toBe(0.7);
  });

  it("reads the network again when a filter's answer has a paper the graph lacks", async () => {
    const { citations, server } = await graphAt();
    const added = { ...DATA.whole.papers[0]!, id: "W1000000099", name: "New 2026" };
    server.network.mockImplementation((ask) => {
      const found = answerFor(ask);
      return Promise.resolve({ ...found, papers: [...found.papers, added], total: 12 });
    });
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(drawn()).toEqual([...idsOf(DATA.reviews), added.id].sort());
    expect(server.asks()).toHaveLength(4);
  });

  it("fits a small network without enlarging it past reading size", async () => {
    Object.assign(pane, { width: 5000, height: 5000 });
    await graphAt();
    expect(last().zoom()).toBe(1.25);
  });

  it("waits to fit until its pane has a size", async () => {
    pane.width = 0;
    const { citations } = await graphAt();
    expect(citations.viewport).toBeNull();
    last().emit("resize");
    expect(citations.viewport).toBeNull();
    pane.width = 300;
    last().emit("resize");
    expect(citations.viewport!.zoom).toBeLessThan(1);
  });

  it("fits again when its pane's width changes, here or during a visit to the table, until the person moves the view", async () => {
    const { citations } = await graphAt();
    const zooms = [citations.viewport!.zoom];
    const resized = (width: number, height = 800) => {
      Object.assign(pane, { width, height });
      last().emit("resize");
      zooms.push(citations.viewport!.zoom);
    };
    resized(300);
    expect(zooms[1]).toBeLessThan(zooms[0]!);
    resized(300, 200);
    resized(0);
    expect(zooms.slice(2)).toEqual([zooms[1], zooms[1]]);
    await goTo("citations-table");
    pane.width = 200;
    await goTo("citations-graph");
    expect(last().zoom()).toBeLessThan(zooms[1]!);
    for (const moved of ["dragpan", "scrollzoom", "pinchzoom"]) {
      citations.fittedTo = 200;
      last().emit(moved);
      const kept = citations.viewport!.zoom;
      resized(700);
      expect(citations.viewport!.zoom).toBe(kept);
    }
  });

  it("repaints on a change of theme, without a new layout", async () => {
    await graphAt();
    const style = vi.spyOn(last(), "style");
    useThemeStore().cycle();
    await settled();
    expect(style).toHaveBeenCalledTimes(1);
    expect(laid.count).toBe(1);
  });

  it("gives way to the message when no paper matches", async () => {
    await graphAt(`?filter=${POSTERS}`);
    expect(view().textContent).toContain("No paper matches these filters");
    expect(host()).toBeNull();
    await click(button("Clear filters"));
    expect(drawn()).toHaveLength(11);
  });

  it("brings Details forward where they are a tab, as the table does", async () => {
    serve();
    await citationsAt(GRAPH, 390);
    expect(host().closest('[class*="60dvh"]')).not.toBeNull();
    paper(HOLM).emit("tap");
    await settled();
    expect(document.querySelector('[data-split] [role="tab"][aria-selected="true"]')?.textContent).toBe("Details");
    await goTo("citations-table");
    expect(row(HOLM).getAttribute("aria-selected")).toBe("true");
  });
});
