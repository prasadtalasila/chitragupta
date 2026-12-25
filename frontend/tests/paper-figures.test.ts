import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import type { PaperPassage } from "@/api/generated/api/paper";
import type { FigureRecord } from "@/api/generated/draft/figures";
import { estimate } from "@/paper/estimate";
import { FIGURES_WAIT_MS, heightOf, placed, sizeOf } from "@/paper/figures";
import PaperReader from "@/paper/PaperReader.vue";
import { useConnectionStore } from "@/stores/connection";
import { useDetailStore } from "@/stores/detail";
import { usePaperStore } from "@/stores/paper";

import { mountWithApp, unmountAll } from "./helpers";
import { articles, FACTORY, INTEROP, OVERVIEW, PAPERS, reader, settle, stubPage, text } from "./paper-dom";

const IMAGE = `${OVERVIEW}_artifacts/picture_000000.png`;

function fig(before: number | null, fields: Partial<FigureRecord> = {}): FigureRecord {
  return { page: 4, caption: "Figure 1: The loop.", cite: "c", image: IMAGE, image_path: IMAGE, bbox: [10, 160, 160, 70], before, ...fields };
}

const passage: PaperPassage = { page: 1, label: "text", text: "words", quotable: true };

describe("placed", () => {
  it("puts a figure above its passage, the next one shown, or below the last", () => {
    expect(placed([fig(2)], [0, 2, 5], false).get(2)?.above).toHaveLength(1);
    expect(placed([fig(3)], [0, 2, 5], false).get(5)?.above).toHaveLength(1);
    expect(placed([fig(6)], [0, 2, 5], false).get(5)?.below).toHaveLength(1);
  });

  it("keeps figures of one place in their order", () => {
    const both = placed([fig(2, { cite: "a" }), fig(1, { cite: "b" })], [0, 2], false).get(2)!.above;
    expect(both.map((one) => one.cite)).toEqual(["a", "b"]);
  });

  it("keeps a captioned figure whose image was never kept, and leaves out one with neither", () => {
    expect(placed([fig(0, { image: null }), fig(0, { image: null, caption: null })], [0], false).get(0)?.above).toHaveLength(1);
    expect(heightOf(fig(0, { image: null }))).toBeLessThan(heightOf(fig(0)));
  });

  it("leaves out a figure with no place, and has nowhere to put one with no rows", () => {
    expect(placed([fig(null)], [0], false).size).toBe(0);
    expect(placed([fig(0)], [], false).size).toBe(0);
  });

  it("shows a focused view only the figures of its own passages", () => {
    expect([...placed([fig(2), fig(4), fig(9)], [2, 3], true).keys()]).toEqual([2]);
  });
});

describe("a figure's size", () => {
  it("is its box in points as CSS pixels, whichever way the page's axis runs", () => {
    expect(sizeOf(fig(0))).toEqual({ width: 200, height: 120 });
    expect(sizeOf(fig(0, { bbox: [10, 70, 160, 160] }))).toEqual({ width: 200, height: 120 });
    expect(sizeOf(fig(0, { bbox: null }))).toBeNull();
    expect(sizeOf(fig(0, { bbox: [10, 70, 10, 160] }))).toBeNull();
  });

  it("is counted in the passage's first guess, scaled down to the column", () => {
    const alone = estimate(passage);
    const small = fig(0);
    const wide = fig(0, { bbox: [0, 900, 960, 0] });
    expect(estimate(passage, { above: [small], below: [] })).toBe(alone + heightOf(small));
    expect(heightOf(wide) - heightOf(small)).toBe(600 - 120);
    expect(heightOf(fig(0, { bbox: null }))).toBeGreaterThan(0);
  });
});

const answers = { figures: [] as FigureRecord[] | null, reason: null as string | null, status: 200, image: 200 };
const gate = { held: false, release: () => undefined as void };

function refusal(status: number) {
  return { ok: false, status, json: () => Promise.resolve({ refusal: { reason: "not_found", message: "gone", exit_code: 1 } }) };
}

function fetched(path: string) {
  const url = new URL(path, "http://x");
  if (url.pathname === "/api/paper/figure") {
    if (answers.image === 0) return Promise.reject(new TypeError("offline"));
    return Promise.resolve(answers.image === 200 ? { ok: true, status: 200, blob: () => Promise.resolve(new Blob(["png"], { type: "image/png" })) } : refusal(answers.image));
  }
  if (url.pathname === "/api/draft/figures") {
    if (gate.held) return new Promise((done) => (gate.release = () => done(fetched(path))));
    if (answers.status === 0) return Promise.reject(new TypeError("offline"));
    if (answers.status !== 200) return Promise.resolve(refusal(answers.status));
    const body = { verb: "draft figures", command: "c", version: "1", notes: [], citekey: OVERVIEW, figures: answers.figures, reason: answers.reason, draft: null, section: null, unmatched: [] };
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
  }
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(PAPERS[url.searchParams.get("citekey")!]) });
}

function calls(pathname: string): string[] {
  return vi.mocked(fetch).mock.calls.map(([path]) => String(path)).filter((path) => new URL(path, "http://x").pathname === pathname);
}

async function open(citekey = OVERVIEW) {
  const mounted = await reader(citekey);
  await settle();
  return mounted;
}

const images = () => [...document.querySelectorAll<HTMLImageElement>("[data-figure] img")];

describe("figures in the reader", () => {
  beforeEach(() => {
    stubPage();
    Object.assign(answers, { figures: [fig(1)], reason: null, status: 200, image: 200 });
    gate.held = false;
    vi.stubGlobal("fetch", vi.fn(fetched));
  });
  afterEach(unmountAll);

  it("shows a figure in the passage it comes before, with its caption and page", async () => {
    await open();
    expect(images()).toHaveLength(1);
    expect(images()[0]!.src).toMatch(/^data:image\/png;base64,/);
    expect(images()[0]!.alt).toBe("Figure 1: The loop.");
    expect(articles()[1]!.contains(images()[0]!)).toBe(true);
    expect(articles()[1]!.querySelector("figcaption")!.textContent).toContain("Figure 1: The loop.");
    expect(articles()[1]!.querySelector("figcaption")!.textContent).toContain("Page 4");
    expect(calls("/api/paper/figure")).toEqual([`/api/paper/figure?${new URLSearchParams({ citekey: OVERVIEW, image: IMAGE })}`]);
  });

  it("names a figure with no caption by its page, or as a figure when it has none, below the last passage", async () => {
    answers.figures = [fig(3, { caption: null }), fig(3, { caption: null, page: null, bbox: null, image: "b.png" })];
    await open();
    expect(images().map((image) => image.alt)).toEqual(["Figure on page 4", "Figure"]);
    expect(articles()[2]!.contains(images()[0]!)).toBe(true);
  });

  it("says that a captioned figure has no image, and asks for none", async () => {
    answers.figures = [fig(1, { image: null, image_path: null }), fig(1, { image: null, image_path: null, page: 5, caption: "Figure 2: The plant." })];
    await open();
    expect([...articles()[1]!.querySelectorAll("[data-figure]")].map((one) => one.textContent)).toEqual([
      "No image was kept for this figure.Figure 1: The loop. · Page 4",
      "No image was kept for this figure.Figure 2: The plant. · Page 5",
    ]);
    expect(calls("/api/paper/figure")).toEqual([]);
  });

  it("does not select the passage when the figure is clicked", async () => {
    await open();
    images()[0]!.click();
    await settle();
    expect(usePaperStore().selected[OVERVIEW]).toBeUndefined();
  });

  it.each([
    [404, "The image file is missing."],
    [0, "The image could not load."],
  ])("keeps the caption when the image answers %s", async (status, said) => {
    answers.image = status;
    await open();
    expect(images()).toHaveLength(0);
    expect(articles()[1]!.textContent).toContain(said);
    expect(articles()[1]!.textContent).toContain("Figure 1: The loop.");
  });

  it("says why when the paper has no figure index, and nothing when it has no figures", async () => {
    Object.assign(answers, { figures: null, reason: "no figure index for it" });
    await open();
    expect(text()).toContain("Figures are not shown: no figure index for it");
    unmountAll();
    Object.assign(answers, { figures: [], reason: null });
    await open();
    expect(document.querySelector("[data-figures-note]")).toBeNull();
  });

  it("keeps the text readable when the figures cannot load, and asks again when the server is back", async () => {
    answers.status = 0;
    await open();
    expect(text()).toContain("The figures could not load.");
    expect(articles()).toHaveLength(3);
    const connection = useConnectionStore();
    connection.link = "offline";
    await settle();
    answers.status = 200;
    connection.link = "connected";
    await settle();
    expect(images()).toHaveLength(1);
  });

  it("asks again for a paper that is open when the figures are forgotten", async () => {
    answers.figures = [];
    await open();
    answers.figures = [fig(1)];
    useDetailStore().forgetFigures();
    await settle();
    await settle();
    expect(images()).toHaveLength(1);
  });

  it("asks for an image once while its paper is open, however often it is drawn", async () => {
    answers.figures = [fig(1), fig(2)];
    await open();
    expect(images()).toHaveLength(2);
    expect(calls("/api/paper/figure")).toHaveLength(1);
  });

  it("asks for no figures of a paper that has no passages to show them in", async () => {
    await open(INTEROP);
    expect(calls("/api/draft/figures")).toEqual([]);
  });

  it("shows another paper its own figures", async () => {
    const { key } = await open();
    answers.figures = [];
    key.value = FACTORY;
    await settle();
    expect(images()).toHaveLength(0);
    expect(calls("/api/draft/figures")).toHaveLength(2);
  });

  it("draws the passages only once the figure index answers, together with its note", async () => {
    gate.held = true;
    Object.assign(answers, { figures: null, reason: "no figure index for it" });
    await open();
    expect(articles()).toHaveLength(0);
    expect(text()).toContain("Loading the paper…");
    expect(text()).not.toContain(`${OVERVIEW} · docling`);
    expect(document.querySelector('[aria-busy="true"]')).not.toBeNull();
    gate.held = false;
    gate.release();
    await settle();
    expect(articles()).toHaveLength(3);
    expect(document.querySelector("[data-figures-note]")?.textContent).toBe("Figures are not shown: no figure index for it");
  });

  it("draws the passages after a bounded wait when the figure index does not answer", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      gate.held = true;
      await open();
      vi.advanceTimersByTime(FIGURES_WAIT_MS - 1);
      await settle();
      expect(articles()).toHaveLength(0);
      vi.advanceTimersByTime(1);
      await settle();
      expect(articles()).toHaveLength(3);
      gate.held = false;
      gate.release();
      await settle();
      expect([articles().length, images().length]).toEqual([3, 1]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("draws a focused view without waiting for the figure index", async () => {
    gate.held = true;
    await mountWithApp({ setup: () => () => h(PaperReader, { citekey: OVERVIEW, only: [1] }) });
    await settle();
    expect(articles()).toHaveLength(1);
  });

  it("keeps the passages drawn while forgotten figures are asked for again", async () => {
    await open();
    gate.held = true;
    useDetailStore().forgetFigures();
    await settle();
    expect(articles()).toHaveLength(3);
    gate.held = false;
    gate.release();
    await settle();
    expect(images()).toHaveLength(1);
  });

  it("waits again for the figures of another paper opened in the same reader", async () => {
    const { key } = await open();
    gate.held = true;
    key.value = FACTORY;
    await settle();
    expect(articles()).toHaveLength(0);
    gate.held = false;
    gate.release();
    await settle();
    expect(articles()).toHaveLength(3);
  });
});
