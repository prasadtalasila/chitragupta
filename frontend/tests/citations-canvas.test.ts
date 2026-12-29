import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";

import { drawn, graphAt, last, made, pane, paper, places, prepareGraph, resizePane, scroller } from "./citations-canvas-fixture";
import { button, click, DATA, HOLM, OVERVIEW, resize, settled } from "./citations-fixture";
import { named } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

beforeEach(() => prepareGraph());
afterEach(() => {
  unmountAll();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const { one } = DATA.around;
const idsOf = (network: CitationsNetwork) => network.papers.map((each) => each.id).sort();
const grid = () => scroller().firstElementChild as HTMLElement;
const height = () => Number.parseInt(grid().style.gridTemplateRows, 10);
const width = () => Number.parseInt(grid().style.width, 10);
const legend = () => [...document.querySelectorAll('[aria-label="Legend"] li')].map((item) => [...item.children].at(-1)!.textContent!.trim());
const inView = (id: string) => {
  const { x, y } = paper(id).renderedPosition();
  return x >= 0 && x <= pane.width && y >= 0 && y <= pane.height - 26;
};

async function withYears(change: Partial<NonNullable<CitationsNetwork["around"]>>, papers = one.papers) {
  return graphAt(undefined, (ask) => Promise.resolve(ask.around ? { ...one, papers, around: { ...one.around!, ...change } } : DATA.whole));
}

describe("the citation graph", () => {
  it("draws nothing, and loads no canvas, until a paper is chosen", async () => {
    const { server } = await graphAt("");
    expect(made).toHaveLength(0);
    expect(server.asks()).toEqual([{}]);
    expect(document.querySelector("[data-citations-start]")).not.toBeNull();
  });

  it("draws the papers around a choice and only the links that touch it, from the cited to the citing paper", async () => {
    await graphAt();
    expect(drawn()).toEqual(idsOf(one));
    expect(last().edges().map((edge) => [edge.target().data("paper"), edge.source().data("paper")])).toEqual(one.edges.map(({ citing, cited }) => [citing, cited]));
    expect(scroller().getAttribute("role")).toBe("img");
    expect(scroller().tabIndex).toBe(0);
    expect(scroller().getAttribute("aria-label")).toContain(`${one.papers.length} papers by year and by citations, and ${one.edges.length} links, each from the cited paper to the paper citing it`);
    expect(document.querySelector("#__________cytoscape_stylesheet")?.hasAttribute("hidden")).toBe(true);
    expect(last().zoom()).toBe(1);
    expect([last().userZoomingEnabled(), last().userPanningEnabled(), last().boxSelectionEnabled(), last().autoungrabify()]).toEqual([false, false, false, true]);
  });

  it("keeps the years at the bottom of what scrolls and the counts at its left, in elements of their own", async () => {
    await graphAt();
    const years = scroller().querySelector("[data-axis-years]")!;
    const counts = scroller().querySelector("[data-axis-counts]")!;
    expect(years.classList).toContain("sticky");
    expect(years.classList).toContain("bottom-0");
    expect(counts.classList).toContain("sticky");
    expect(counts.classList).toContain("left-0");
    expect([...years.querySelectorAll("text")].map((text) => text.textContent)).toEqual(["2017", "2018", "2019", "2021", "2022", "2023", "2024", "2025", "2026"]);
    expect([...counts.querySelectorAll("text")].map((text) => text.textContent)).toEqual(expect.arrayContaining(["10", "100", "1,000"]));
  });

  it("moves the drawing under the axes as the pane is scrolled", async () => {
    await graphAt();
    Object.assign(scroller(), { scrollLeft: 120, scrollTop: 40 });
    scroller().dispatchEvent(new Event("scroll"));
    expect(last().pan()).toEqual({ x: -120, y: -40 });
  });

  it("is laid out once, for the size its pane has when it first shows", async () => {
    pane.width = 0;
    await graphAt();
    expect(last().nodes()).toHaveLength(0);
    expect(grid().querySelectorAll("rect")).toHaveLength(0);
    const added = vi.spyOn(last(), "add");
    await resizePane({ width: 600 });
    expect(added).toHaveBeenCalledTimes(1);
    expect(drawn()).toEqual(idsOf(one));
    await resizePane({ width: 0 });
    await resizePane({ width: 600 });
    expect(added).toHaveBeenCalledTimes(1);
  });

  it("gives a paper 72 pixels, 56 on a phone, and the longest name's width with names on", async () => {
    const { citations } = await graphAt();
    const [holm, others] = [places()[HOLM]!, places()];
    expect(width()).toBeGreaterThan(9 * 72);
    pane.width = 300;
    await resizePane({ width: 300 });
    const plain = width();
    expect(plain).toBeGreaterThanOrEqual(9 * 72);
    resize(390);
    await settled();
    expect(width()).toBeLessThan(plain);
    resize(1440);
    await settled();
    await click(button("Names"));
    expect(citations.settings.names).toBe(true);
    expect(width()).toBeGreaterThan(9 * 130);
    expect(last().nodes().filter((node) => node.data("label") !== "").length).toBeGreaterThan(0);
    await click(button("Names"));
    expect(width()).toBe(plain);
    expect(last().nodes().every((node) => node.data("label") === "")).toBe(true);
    expect(holm.y).toBe(others[HOLM]!.y);
  });

  it("keeps the paper in the middle where it was when the names widen the graph", async () => {
    const { citations } = await graphAt();
    await resizePane({ width: 400 });
    Object.assign(scroller(), { scrollLeft: 200 });
    scroller().dispatchEvent(new Event("scroll"));
    const middle = last().nodes().map((node) => ({ id: node.data("paper") as string, x: node.renderedPosition().x })).sort((a, b) => Math.abs(a.x - 200) - Math.abs(b.x - 200))[0]!;
    citations.settings.names = true;
    await settled();
    expect(Math.abs(paper(middle.id).renderedPosition().x - middle.x)).toBeLessThan(80);
    expect(inView(middle.id)).toBe(true);
  });

  it("is a half taller with +, back with −, never less than the pane nor more than six", async () => {
    await graphAt();
    const [taller, shorter] = [named<HTMLButtonElement>("Stretch the citation axis"), named<HTMLButtonElement>("Shrink the citation axis")];
    expect([height(), shorter.disabled]).toEqual([600, true]);
    await click(taller);
    expect(height()).toBe(900);
    await click(shorter);
    expect(height()).toBe(600);
    for (let press = 0; press < 5; press += 1) await click(taller);
    expect([height(), taller.disabled]).toEqual([3600, true]);
  });

  it("fits the whole graph in the pane with Fit, and goes back to the scrolled one; + and − leave it", async () => {
    const { citations } = await graphAt();
    await resizePane({ width: 300 });
    const before = width();
    await click(button("Fit"));
    expect([width(), height()]).toEqual([300, 600]);
    expect(button("Fit").getAttribute("aria-pressed")).toBe("true");
    expect(last().nodes().filter((node) => node.renderedPosition().x >= 300 || node.renderedPosition().y >= 600)).toHaveLength(0);
    await click(button("Fit"));
    expect(width()).toBe(before);
    await click(button("Fit"));
    await click(named("Stretch the citation axis"));
    expect([citations.settings.fit, height()]).toEqual([false, 900]);
  });
});

describe("the legend of the citation graph", () => {
  it("names each paper chosen with its links, then only the kinds that are drawn, and the arrow", async () => {
    await graphAt(`?around=${OVERVIEW}&around=${HOLM}`);
    expect(legend()).toEqual([`${OVERVIEW} and its links`, "Holm 2017 and its links", "in corpus", "outside", "retracted", "from the cited paper to the paper citing it"]);
  });

  it("explains an estimated year and an unknown count where there is one", async () => {
    const papers = one.papers.filter((each) => each.kind === "corpus").map((each) => (each.id === OVERVIEW ? each : { ...each, values: { year: 2020 } }));
    await withYears({ years: { [OVERVIEW]: { year: 2015, after: 2015, before: null } } }, papers);
    expect(legend()).toEqual([`${OVERVIEW} and its links`, "in corpus", "year estimated", "citations unknown", "from the cited paper to the paper citing it"]);
  });
});
