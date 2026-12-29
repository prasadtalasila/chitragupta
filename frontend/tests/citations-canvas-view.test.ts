import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { defaults } from "@/citations/query";
import { useThemeStore } from "@/stores/theme";

import { drawn, graphAt, last, made, pane, paper, places, prepareGraph, resizePane, scroller } from "./citations-canvas-fixture";
import { ANOMALY, citationsAt, DATA, details, goTo, HOLM, OVERVIEW, REVIEWS, serve, settled } from "./citations-fixture";
import { press } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

beforeEach(() => prepareGraph());
afterEach(() => {
  unmountAll();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const { one, two } = DATA.around;
const idsOf = (network: CitationsNetwork) => network.papers.map((each) => each.id).sort();
const tip = () => document.querySelector("[data-citation-tip]");
const inView = (id: string) => {
  const { x, y } = paper(id).renderedPosition();
  return x >= 0 && x <= pane.width && y >= 0 && y <= pane.height - 26;
};

async function withYears(change: Partial<NonNullable<CitationsNetwork["around"]>>, papers = one.papers) {
  return graphAt(undefined, (ask) => Promise.resolve(ask.around ? { ...one, papers, around: { ...one.around!, ...change } } : DATA.whole));
}

describe("the view of the citation graph", () => {
  it("scrolls first to the first paper chosen, then to one that is added", async () => {
    pane.width = 200;
    const { citations } = await graphAt();
    await resizePane({ width: 200, height: 226 });
    expect(inView(OVERVIEW)).toBe(true);
    expect(scroller().scrollLeft).toBeGreaterThan(0);
    citations.addAround(HOLM);
    await settled();
    expect(drawn()).toEqual(idsOf(two));
    expect(inView(HOLM)).toBe(true);
    expect(last().getElementById(`p:${HOLM}`).hasClass("chosen-2")).toBe(true);
  });

  it("scrolls down to a chosen paper far below, and stays at the start for one without a year", async () => {
    const low = "W1000000005";
    await withYears({ chosen: [low] });
    await resizePane({ height: 226 });
    unmountAll();
    pane.height = 226;
    await withYears({ chosen: [low] });
    expect(scroller().scrollTop).toBeGreaterThan(0);
    unmountAll();
    await withYears({}, one.papers.map((each) => (each.id === OVERVIEW ? { ...each, values: {} } : each)));
    expect([scroller().scrollLeft, scroller().scrollTop]).toEqual([0, 0]);
  });

  it("waits with another answer until its pane has a size", async () => {
    pane.width = 0;
    const { citations } = await graphAt();
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(last().nodes()).toHaveLength(0);
    await resizePane({ width: 500 });
    expect(drawn()).toEqual(idsOf(DATA.around.reviews));
  });

  it("draws an answer that comes behind a tab when it shows again, where it was scrolled to", async () => {
    const { citations } = await graphAt();
    await resizePane({ width: 300 });
    const target = paper(HOLM).position().x;
    Object.assign(scroller(), { scrollLeft: 120 });
    scroller().dispatchEvent(new Event("scroll"));
    const kept = { ...citations.scrolled! };
    await resizePane({ width: 0 });
    Object.assign(scroller(), { scrollLeft: 0 });
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect([citations.scrolled, last().pan().x, last().nodes().length]).toEqual([kept, -120, one.papers.length]);
    Object.assign(scroller(), { scrollLeft: 120 });
    await resizePane({ width: 300 });
    expect(drawn()).toEqual(idsOf(DATA.around.reviews));
    expect(last().pan().x).toBe(-scroller().scrollLeft);
    expect(target).toBeGreaterThan(0);
  });

  it("agrees with its axes again after a visit to another tab", async () => {
    await graphAt();
    await resizePane({ width: 300 });
    await resizePane({ width: 0 });
    Object.assign(scroller(), { scrollLeft: 90 });
    await resizePane({ width: 300 });
    expect(last().pan().x).toBe(-90);
  });

  it("brings a paper sent to it behind a tab into view when it first shows", async () => {
    pane.width = 0;
    await graphAt(`?around=${OVERVIEW}&sel=${HOLM}&show=node`);
    expect(last().nodes()).toHaveLength(0);
    await resizePane({ width: 200, height: 226 });
    expect(inView(HOLM)).toBe(true);
  });

  it("goes to the first paper chosen when nothing that was in view is left", async () => {
    const { citations } = await graphAt(`?around=${ANOMALY}&around=${OVERVIEW}`, (ask) => Promise.resolve(ask.around ? (ask.filter ? DATA.around.reviews : one) : DATA.whole));
    await resizePane({ width: 200 });
    Object.assign(scroller(), { scrollLeft: 0 });
    scroller().dispatchEvent(new Event("scroll"));
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(drawn()).toEqual(idsOf(DATA.around.reviews));
    expect(inView(OVERVIEW)).toBe(true);
  });

  it("comes back scrolled as it was after a visit to the table", async () => {
    await graphAt();
    await resizePane({ width: 300 });
    Object.assign(scroller(), { scrollLeft: 77, scrollTop: 5 });
    scroller().dispatchEvent(new Event("scroll"));
    const first = last();
    const gone = scroller();
    await goTo("citations-table");
    gone.dispatchEvent(new Event("scroll"));
    expect(first.destroyed()).toBe(true);
    await goTo("citations-graph");
    expect(made).toHaveLength(2);
    expect([scroller().scrollLeft, last().pan().x]).toEqual([77, -77]);
  });

  it("opens the popup on a click, marks the paper, and lets it go on Esc", async () => {
    const { citations } = await graphAt();
    paper(HOLM).emit("tap");
    await settled();
    expect(citations.settings.sel).toBe(HOLM);
    expect(details().querySelector("h3")?.textContent).toContain("Shadow Models");
    expect(paper(HOLM).hasClass("selected")).toBe(true);
    await press(document.activeElement as HTMLElement, "Escape");
    expect(citations.settings.sel).toBeNull();
    expect(document.activeElement).toBe(scroller());
    expect(last().nodes(".selected")).toHaveLength(0);
    last().edges()[0]!.emit("tap");
    last().emit("tap");
    expect(citations.settings.sel).toBeNull();
  });

  it("shows the name, title, year and citations of the paper under the pointer, until it leaves or the graph changes", async () => {
    const { citations } = await graphAt();
    paper(HOLM).emit("mouseover");
    await settled();
    expect([...tip()!.children].map((line) => line.textContent)).toEqual(["Holm 2017", "Shadow Models for Machines (made-up paper)", "2017 · 1,840 citations"]);
    expect(tip()!.className).not.toContain("-translate-y-full");
    paper(HOLM).emit("mouseout");
    await settled();
    expect(tip()).toBeNull();
    paper("W1000000005").emit("mouseover");
    await settled();
    expect(tip()!.className).toContain("-translate-y-full");
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(tip()).toBeNull();
    paper(OVERVIEW).emit("mouseover");
    citations.select(OVERVIEW);
    await settled();
    expect(tip()).toBeNull();
  });

  it("says in words that a year is estimated and a count unknown, and that one citation is one", async () => {
    const values = (id: string, count: number | undefined) => one.papers.map((each) => (each.id === id ? { ...each, title: null, values: count === undefined ? {} : { cited_by_count: count } } : each));
    await withYears({ years: { [HOLM]: { year: 2015, after: 2011, before: 2018 } } }, values(HOLM, undefined));
    paper(HOLM).emit("mouseover");
    await settled();
    expect([...tip()!.children].map((line) => line.textContent)).toEqual(["Holm 2017", "about 2015, estimated · citations unknown"]);
    expect(paper(HOLM).classes()).toEqual(expect.arrayContaining(["estimated", "uncounted"]));
    unmountAll();
    await withYears({ years: { [HOLM]: { year: 2015, after: 2011, before: 2018 } } }, values(HOLM, 1));
    paper(HOLM).emit("mouseover");
    await settled();
    expect(tip()!.lastElementChild!.textContent).toBe("about 2015, estimated · 1 citation");
  });

  it("moves so that the chosen paper is not under the popup", async () => {
    await graphAt();
    await resizePane({ width: 400 });
    Object.assign(scroller(), { scrollLeft: 0 });
    scroller().dispatchEvent(new Event("scroll"));
    const target = last().nodes().filter((node) => node.renderedPosition().x > 300 && node.renderedPosition().x < 380)[0]!;
    const { x } = target.renderedPosition();
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return { left: this.matches("[data-detail-popup]") ? x - 5 : 0, top: 0, right: 400, bottom: 600 } as DOMRect;
    });
    target.emit("tap");
    await settled();
    expect(target.renderedPosition().x).toBeLessThan(x - 5);
    expect(last().pan().x).toBe(-scroller().scrollLeft);
  });

  it("looks again for where it stands before each press and on being pointed at", async () => {
    await graphAt();
    const renderer = vi.spyOn(last() as unknown as { renderer(): unknown }, "renderer");
    for (const type of ["pointerenter", "pointerdown"]) document.querySelector("[data-citation-canvas]")!.dispatchEvent(new Event(type));
    expect(renderer).toHaveBeenCalledTimes(2);
  });

  it("repaints on a change of theme, without a new layout", async () => {
    await graphAt();
    const style = vi.spyOn(last(), "style");
    const added = vi.spyOn(last(), "add");
    useThemeStore().$patch({ systemDark: true });
    await settled();
    expect(style).toHaveBeenCalledTimes(1);
    expect(added).not.toHaveBeenCalled();
  });

  it("opens on a phone, above the fold of its own page", async () => {
    serve();
    await citationsAt(`/corpus/citations/graph?around=${OVERVIEW}`, 390);
    expect(scroller().closest('[class*="60dvh"]')).not.toBeNull();
    paper(HOLM).emit("tap");
    await settled();
    expect(document.querySelector('[role="dialog"]')?.getAttribute("aria-label")).toBe("Holm 2017");
  });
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
