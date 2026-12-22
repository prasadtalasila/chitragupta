import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { drawn, graphAt, idsOf, laid, last, pane, paper, places, prepareGraph } from "./citations-canvas-fixture";
import { ANOMALY, DATA, goTo, HOLM, OVERVIEW, REVIEWS, rows, settled } from "./citations-fixture";
import { unmountAll } from "./helpers";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

beforeEach(prepareGraph);
afterEach(unmountAll);

describe("the view of the citation graph", () => {
  it("fits every paper, the hidden ones too, so clearing the filter it opened with leaves none outside", async () => {
    Object.assign(pane, { width: 300, height: 250 });
    const { citations } = await graphAt(`?filter=${REVIEWS}`);
    expect(drawn()).toEqual(idsOf(DATA.reviews));
    const before = { places: places(), zoom: last().zoom(), pan: { ...last().pan() } };
    citations.clearFilters();
    await settled();
    expect(drawn()).toHaveLength(11);
    const outside = last().nodes().filter((node) => {
      const { x, y } = node.renderedPosition();
      const half = node.renderedWidth() / 2;
      return x < half || y < half || x > pane.width - half || y > pane.height - half;
    });
    expect(outside.map((node) => node.id())).toEqual([]);
    expect({ places: places(), zoom: last().zoom(), pan: { ...last().pan() } }).toEqual(before);
  });

  it("draws nothing for a network with no papers", async () => {
    const { citations } = await graphAt("", () => Promise.resolve({ ...DATA.whole, papers: [], edges: [], total: 0 }));
    expect(last().nodes()).toHaveLength(0);
    expect(citations.viewport).toBeNull();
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
});
