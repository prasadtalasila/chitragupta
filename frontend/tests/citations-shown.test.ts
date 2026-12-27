import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";

import { drawn, last, paper, prepareGraph } from "./citations-canvas-fixture";
import { button, citationsAt, click, DATA, HOLM, OVERVIEW, resize, row, serve, settled } from "./citations-fixture";
import { named, press, type } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";
import { key } from "./paper-dom";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

const into = vi.fn();

beforeEach(() => {
  prepareGraph();
  into.mockClear();
  Element.prototype.scrollIntoView = into as never;
});
afterEach(unmountAll);

const popup = () => document.querySelector<HTMLElement>("[data-detail-popup]");
const marked = () => [...document.querySelectorAll('[data-citation-row][aria-selected="true"]')].map((found) => found.getAttribute("data-id"));
const canvas = () => document.querySelector("[data-citation-canvas]") as HTMLElement;
const rowButton = (id: string) => row(id).querySelector("button")!;
const esc = () => key(document.activeElement!, { key: "Escape" });
const hiding = (ask: { find?: unknown; filter?: unknown }) => {
  const filters = (ask.filter ?? []) as string[];
  const hides = Boolean(ask.find) || filters.includes("work_type:review");
  return Promise.resolve({ ...DATA.whole, papers: DATA.whole.papers.filter((one) => !(hides && one.id === HOLM)) });
};
const at = (view: string, more: string, id = OVERVIEW) => {
  serve(hiding);
  return citationsAt(`/corpus/citations/${view}?sel=${id}${more}`);
};

describe("a paper shown on the table, marked with its popup closed", () => {
  it("puts the row in view with the focus, and the popup closed", async () => {
    await at("table", "&show=row");
    expect([popup(), marked(), document.activeElement, into.mock.contexts]).toEqual([null, [OVERVIEW], rowButton(OVERVIEW), [rowButton(OVERVIEW)]]);
  });

  it("opens the popup from the marked row, and Esc on the row lets it go", async () => {
    const { router } = await at("table", "&show=row");
    await click(rowButton(OVERVIEW));
    expect([popup()?.getAttribute("aria-label"), router.currentRoute.value.query]).toEqual([OVERVIEW, { sel: OVERVIEW }]);
    await router.replace(`/corpus/citations/table?sel=${OVERVIEW}&show=row`);
    await settled();
    expect(popup()).toBeNull();
    esc();
    await settled();
    expect([popup(), marked(), router.currentRoute.value.query]).toEqual([null, [], {}]);
  });

  it("clears the words to find that hide the paper and keeps the filters and the sort", async () => {
    const { router, citations } = await at("table", "&find=review&filter=cited_by_count:10..&sort=year&desc=1&show=row", HOLM);
    expect(router.currentRoute.value.query).toEqual({ filter: ["cited_by_count:10.."], sort: "year", desc: "1", sel: HOLM, show: "row" });
    expect([citations.settings.find, popup(), marked(), document.activeElement]).toEqual(["", null, [HOLM], rowButton(HOLM)]);
  });

  it("leaves the words to find that keep the paper", async () => {
    const { citations } = await at("table", "&find=review&show=row");
    expect(citations.settings.find).toBe("review");
    expect([popup(), marked()]).toEqual([null, [OVERVIEW]]);
  });

  it("opens the popup and says a filter hides the paper when one still does", async () => {
    const { router, citations } = await at("table", "&find=x&filter=work_type:review&show=row", HOLM);
    expect(citations.settings.find).toBe("");
    expect(router.currentRoute.value.query).toEqual({ filter: ["work_type:review"], sel: HOLM });
    expect(popup()!.querySelector("[data-hidden]")!.textContent).toBe("A filter hides this paper in the table.");
    expect(row(HOLM)).toBeNull();
  });

  it("opens the popup at once, with the line, where a filter alone hides it", async () => {
    await at("table", "&filter=work_type:review&show=row", HOLM);
    expect(popup()!.querySelector("[data-hidden]")).not.toBeNull();
  });

  it("keeps the words typed after arriving, also at a new width, and opens no popup for a filter that later hides the row", async () => {
    const { citations, router } = await at("table", "&show=row", HOLM);
    expect(marked()).toEqual([HOLM]);
    const box = named("Filter papers…");
    type(box, "anomaly");
    await press(box, "Enter");
    await settled();
    resize(1000);
    await settled();
    expect([citations.settings.find, popup(), router.currentRoute.value.query]).toEqual(["anomaly", null, { find: "anomaly", sel: HOLM, show: "row" }]);
    citations.dropFind();
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect([popup(), row(HOLM), router.currentRoute.value.query.show]).toEqual([null, null, "row"]);
  });

  it("judges hiding on an answer that came, however many tries it takes", async () => {
    let fail = true;
    const server = serve((ask) => (!ask.find && ask.filter && fail ? Promise.reject(new Refusal("no answer")) : hiding(ask)));
    const { router } = await citationsAt(`/corpus/citations/table?sel=${HOLM}&find=x&filter=work_type:review&show=row`);
    expect(server.asks().length).toBeGreaterThan(1);
    expect(popup()).toBeNull();
    fail = false;
    await click(button("Try again"));
    expect(popup()!.querySelector("[data-hidden]")).not.toBeNull();
    expect(router.currentRoute.value.query).toEqual({ filter: ["work_type:review"], sel: HOLM });
  });

  it("leaves what the person sets before the answer to the person, with the answer held back", async () => {
    let release!: () => void;
    const held = new Promise<void>((resolve) => (release = resolve));
    serve((ask) => ((ask.filter as string[] | undefined)?.length === 1 && !ask.find && ask.filter![0] === "cited_by_count:10.." ? held.then(() => hiding(ask)) : hiding(ask)));
    const { citations, router } = await citationsAt(`/corpus/citations/table?sel=${HOLM}&find=x&filter=cited_by_count:10..&show=row`);
    expect(citations.settings.find).toBe("");
    citations.setFilter("work_type", ["review"]);
    await settled();
    resize(1000);
    await settled();
    release();
    await settled();
    expect([popup(), router.currentRoute.value.query.show]).toEqual([null, "row"]);
  });

  it("goes on with the arrival's own clearing in a view mounted at a new width while the answer is held back", async () => {
    let release!: () => void;
    const held = new Promise<void>((resolve) => (release = resolve));
    serve((ask) => (!ask.find && ask.filter ? held.then(() => hiding(ask)) : hiding(ask)));
    const { router } = await citationsAt(`/corpus/citations/table?sel=${HOLM}&find=x&filter=work_type:review&show=row`);
    resize(1000);
    await settled();
    release();
    await settled();
    expect(popup()!.querySelector("[data-hidden]")).not.toBeNull();
    expect(router.currentRoute.value.query).toEqual({ filter: ["work_type:review"], sel: HOLM });
  });

  it("leaves words typed after a failed first read to the person, however the answer comes", async () => {
    let fail = true;
    serve((ask) => (fail && ask.find ? Promise.reject(new Refusal("no answer")) : hiding(ask)));
    const { citations } = await citationsAt(`/corpus/citations/table?sel=${HOLM}&find=x&show=row`);
    const box = named("Filter papers…");
    type(box, "anomaly");
    await press(box, "Enter");
    resize(1000);
    await settled();
    fail = false;
    await click(button("Try again"));
    expect([citations.settings.find, popup()]).toEqual(["anomaly", null]);
  });

  it("judges at once where the words to find are blank", async () => {
    const { citations, router } = await at("table", "&find=%20&filter=work_type:review&show=row", HOLM);
    expect([citations.settings.find, router.currentRoute.value.query.show]).toEqual(["", undefined]);
    expect(popup()!.querySelector("[data-hidden]")).not.toBeNull();
  });

  it("is placed once, at a new width", async () => {
    await at("table", "&show=row");
    resize(1000);
    await settled();
    resize(390);
    await settled();
    expect([into.mock.calls.length, popup(), marked()]).toEqual([1, null, [OVERVIEW]]);
  });
});

describe("a paper shown on the graph, marked with its popup closed", () => {
  it("brings the node into view with the focus on the canvas and the popup closed", async () => {
    await at("graph", "&show=node");
    expect([popup(), document.activeElement, paper(OVERVIEW).hasClass("selected")]).toEqual([null, canvas(), true]);
  });

  it("opens the popup from the marked node, and a press on empty canvas lets it go", async () => {
    const { router } = await at("graph", "&show=node");
    paper(OVERVIEW).emit("tap");
    await settled();
    expect([popup()?.getAttribute("aria-label"), router.currentRoute.value.query]).toEqual([OVERVIEW, { sel: OVERVIEW }]);
    await router.replace(`/corpus/citations/graph?sel=${OVERVIEW}&show=node`);
    await settled();
    last().emit("tap");
    await settled();
    expect([popup(), router.currentRoute.value.query]).toEqual([null, {}]);
  });

  it("lets the marked node go on Esc on the canvas", async () => {
    const { router } = await at("graph", "&show=node");
    esc();
    await settled();
    expect([popup(), router.currentRoute.value.query]).toEqual([null, {}]);
  });

  it("keeps the filter's papers on the graph, and says a filter hides this one on the graph", async () => {
    const { router } = await at("graph", "&filter=work_type:review&show=node", HOLM);
    expect(drawn()).not.toContain(HOLM);
    expect(router.currentRoute.value.query).toEqual({ filter: ["work_type:review"], sel: HOLM });
    expect(popup()!.querySelector("[data-hidden]")!.textContent).toBe("A filter hides this paper on the graph.");
  });

  it("moves no view for a filter, so that arriving is the one move", async () => {
    const { citations } = await at("graph", "&show=node");
    const before = { zoom: last().zoom(), pan: { ...last().pan() } };
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect({ zoom: last().zoom(), pan: { ...last().pan() } }).toEqual(before);
  });

  it("opens no popup for a filter that later hides the marked node", async () => {
    const { citations, router } = await at("graph", "&show=node", HOLM);
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect([popup(), router.currentRoute.value.query.show]).toEqual([null, "node"]);
  });
});
