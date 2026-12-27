import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useThemeStore } from "@/stores/theme";

import { drawn, GRAPH, graphAt, idsOf, laid, last, made, paper, places, prepareGraph } from "./citations-canvas-fixture";
import { ANOMALY, answerFor, button, citationsAt, click, DATA, details, goTo, HOLM, OVERVIEW, POSTERS, row, serve, settled, view } from "./citations-fixture";
import { press } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

beforeEach(prepareGraph);
afterEach(unmountAll);

const host = () => document.querySelector("[data-citation-canvas]") as HTMLElement;
const legend = () => [...document.querySelectorAll('[aria-label="Legend"] li')].map((item) => (item.querySelector("span:not([aria-hidden])") ?? item).textContent!.trim());

describe("the citation graph", () => {
  it("draws every paper and link in place of the table, with its legend and a name that counts them", async () => {
    await graphAt();
    expect(document.querySelector("[data-citation-table]")).toBeNull();
    expect(drawn()).toEqual(idsOf(DATA.whole));
    expect(last().edges()).toHaveLength(25);
    expect(legend()).toEqual(["in corpus", "outside", "retracted", "cites", "bigger = cited more", "dashed = citations unknown"]);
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

  it("explains the dashed border only when some paper has no citation count", async () => {
    const fields = DATA.whole.fields.map((field) => (field.name === "cited_by_count" ? { ...field, known: 11 } : field));
    await graphAt("", () => Promise.resolve({ ...DATA.whole, fields }));
    expect(legend().at(-1)).toBe("bigger = cited more");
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

  it("selects on a click, so the popup shows it and the rest dims until it closes, and does nothing on a link or empty space", async () => {
    const { citations } = await graphAt();
    for (const release of [() => press(document.activeElement as HTMLElement, "Escape"), () => (document.querySelector('[aria-label="Close"]') as HTMLElement).click()]) {
      paper(HOLM).emit("tap");
      await settled();
      expect(citations.settings.sel).toBe(HOLM);
      expect(details().querySelector("h3")?.textContent).toContain("Shadow Models");
      expect(document.activeElement).toBe(document.querySelector("[data-popup-body]"));
      expect([paper(HOLM), paper(OVERVIEW), paper(ANOMALY)].map((node) => node.classes().join(" "))).toEqual(["near selected", "near", "dim"]);
      await release();
      await settled();
      expect(citations.settings.sel).toBeNull();
      expect(document.activeElement).toBe(host());
      expect(last().elements(".dim")).toHaveLength(0);
    }
    last().edges()[0]!.emit("tap");
    last().emit("tap");
    expect(citations.settings.sel).toBeNull();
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

  it("lets go of a paper under the pointer that a filter hides or a new draw replaces", async () => {
    const { citations } = await graphAt();
    const ways = [
      () => citations.setFilter("work_type", ["review"]),
      () => citations.checkAgain(),
    ];
    for (const way of ways) {
      citations.clearFilters();
      await settled();
      paper(HOLM).emit("mouseover");
      await settled();
      way();
      await settled();
      expect(host().hasAttribute("title")).toBe(false);
      citations.clearFilters();
      await settled();
      expect(last().elements(".dim")).toHaveLength(0);
    }
    paper(OVERVIEW).emit("mouseover");
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(host().hasAttribute("title")).toBe(true);
  });

  it("does not open the reader on a second click in a row", async () => {
    const { router } = await graphAt();
    paper(OVERVIEW).emit("tap");
    paper(OVERVIEW).emit("dbltap");
    await settled();
    expect(router.currentRoute.value.path).toBe(GRAPH);
  });

  it("moves the graph so the chosen paper is not under the popup", async () => {
    const { citations } = await graphAt();
    const { x, y } = paper(HOLM).renderedPosition();
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return { left: this.matches("[data-detail-popup]") ? x - 5 : 0, top: 0, right: 800, bottom: 800 } as DOMRect;
    });
    paper(HOLM).emit("tap");
    await settled();
    expect(paper(HOLM).renderedBoundingBox().x2).toBeLessThanOrEqual(x - 5);
    expect(paper(HOLM).renderedPosition().y).toBe(y);
    const pan = { ...last().pan() };
    citations.select(null);
    await settled();
    expect(last().pan()).toEqual(pan);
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

  it("repaints on a change of theme, without a new layout", async () => {
    await graphAt();
    const style = vi.spyOn(last(), "style");
    useThemeStore().$patch({ systemDark: true });
    await settled();
    expect(style).toHaveBeenCalledTimes(1);
    useThemeStore().toggle();
    await settled();
    expect(style).toHaveBeenCalledTimes(2);
    expect(laid.count).toBe(1);
  });

  it("gives way to the message when no paper matches", async () => {
    await graphAt(`?filter=${POSTERS}`);
    expect(view().textContent).toContain("No paper matches these filters");
    expect(host()).toBeNull();
    await click(button("Clear filters"));
    expect(drawn()).toHaveLength(11);
  });

  it("opens the popup on a phone, and keeps it over a visit to the table", async () => {
    serve();
    await citationsAt(GRAPH, 390);
    expect(host().closest('[class*="60dvh"]')).not.toBeNull();
    paper(HOLM).emit("tap");
    await settled();
    expect(document.querySelector('[role="dialog"]')?.getAttribute("aria-label")).toBe("Holm 2017");
    await goTo("citations-table");
    expect(row(HOLM).getAttribute("aria-selected")).toBe("true");
  });
});
