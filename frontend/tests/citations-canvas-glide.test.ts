import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { defaults } from "@/citations/query";

import { graphAt, last, paper, places, prepareGraph, resizePane } from "./citations-canvas-fixture";
import { HOLM, OVERVIEW, REVIEWS, settled } from "./citations-fixture";
import { unmountAll } from "./helpers";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

beforeEach(() => prepareGraph());
afterEach(() => {
  unmountAll();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("what a change of the citation graph moves", () => {
  async function moving(motion: boolean) {
    vi.unstubAllGlobals();
    prepareGraph(motion);
    const mounted = await graphAt();
    const before = places();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    mounted.citations.setFilter("work_type", ["review"]);
    await settled();
    return { ...mounted, before };
  }

  it("glides to its new place, the links back when it has arrived", async () => {
    const { before, citations } = await moving(true);
    expect(places()[OVERVIEW]).toEqual(before[OVERVIEW]);
    expect(paper(OVERVIEW).animated()).toBe(true);
    expect(last().edges(".waiting")).toHaveLength(1);
    vi.advanceTimersByTime(300);
    expect(last().edges(".waiting")).toHaveLength(0);
    citations.adopt({ ...defaults(), around: [OVERVIEW], filters: [REVIEWS], find: " " });
    await settled();
    expect(last().edges(".waiting")).toHaveLength(0);
  });

  it("puts what is new at its place at once, and moves nothing for the same papers read again", async () => {
    const { citations } = await moving(true);
    vi.advanceTimersByTime(300);
    citations.clearFilters();
    await settled();
    expect([paper(HOLM).animated(), paper(OVERVIEW).animated()]).toEqual([false, true]);
    vi.advanceTimersByTime(300);
    citations.graph.retry();
    await settled();
    expect(last().edges(".waiting")).toHaveLength(0);
  });

  it("glides on from where the papers are when the graph changes again on the way", async () => {
    const { citations } = await moving(true);
    const seen = { x: places()[OVERVIEW]!.x + 7, y: places()[OVERVIEW]!.y + 3 };
    paper(OVERVIEW).position({ ...seen });
    citations.clearFilters();
    await settled();
    expect([places()[OVERVIEW], paper(OVERVIEW).animated()]).toEqual([seen, true]);
    vi.advanceTimersByTime(300);
    expect(places()[OVERVIEW]).not.toEqual(seen);
    expect(last().edges(".waiting")).toHaveLength(0);
  });

  it("does nothing more once the graph is left on the way", async () => {
    await moving(true);
    const gone = last();
    unmountAll();
    expect(gone.destroyed()).toBe(true);
    expect(() => vi.advanceTimersByTime(300)).not.toThrow();
  });

  it("goes there at once where the reader asked for less motion", async () => {
    const { before } = await moving(false);
    expect(places()[OVERVIEW]).not.toEqual(before[OVERVIEW]);
    expect(paper(OVERVIEW).animated()).toBe(false);
    expect(last().edges(".waiting")).toHaveLength(0);
  });

  it("goes there at once when only the pane changed its size", async () => {
    vi.unstubAllGlobals();
    prepareGraph(true);
    await graphAt();
    await resizePane({ height: 326 });
    expect(last().nodes().toArray().some((node) => node.animated())).toBe(false);
  });
});
