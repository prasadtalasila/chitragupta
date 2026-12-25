import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, nextTick, ref } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import type { FigureRecord } from "@/api/generated/draft/figures";
import type { SourcePassage } from "@/api/generated/review/sources";
import { startReason } from "@/cards/sources/labels";
import { FIGURES_WAIT_MS } from "@/paper/figures";
import PaperOverlay, { type OverlayPassage } from "@/paper/PaperOverlay.vue";
import { useConnectionStore } from "@/stores/connection";
import { usePaperStore } from "@/stores/paper";

import { mountWithApp, unmountAll } from "./helpers";
import { FACTORY, scroll, stubPage } from "./paper-dom";
import { card, dialog, named, overlay, PAPER, paperServer, passageAt, passages, said, settled } from "./source-overlay-data";

const ALL = ["0", "1", "2", "3", "4", "5"];
const header = () => said(dialog().querySelector("[data-matched]"));
const reasons = () => [...dialog().querySelectorAll("[data-reason-says]")].map((found) => said(found));
const onPage = (page: number | null): SourcePassage => ({ page, text: null, digest: null, index: null, count: 6 });
const UNCHECKED = "Not checked yet: no passage is matched to this sentence. Showing the paper from its start.";

const FIGURE: FigureRecord = { page: 4, caption: "Figure 1: The loop.", cite: "c", image: null, image_path: null, bbox: null, before: 1 };

function withFigures(answered: Promise<unknown>, figure = FIGURE) {
  const papers = paperServer();
  const body = { verb: "draft figures", command: "c", version: "1", notes: [], citekey: FACTORY, figures: [figure], reason: null, draft: null, section: null, unmatched: [] };
  return vi.fn(async (path: string) => {
    if (!path.includes("/api/draft/figures")) return papers(path);
    await answered;
    return { ok: true, status: 200, json: () => Promise.resolve(body) };
  });
}

describe("the overlay on a paper whose match is a whole page", () => {
  beforeEach(() => {
    stubPage();
    vi.spyOn(Element.prototype, "scrollHeight", "get").mockReturnValue(1200);
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(200);
    vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(200);
    vi.stubGlobal("fetch", paperServer());
  });
  afterEach(() => {
    unmountAll();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("opens the whole paper scrolled to the first passage of that page, marked", async () => {
    await overlay(card({ passage: onPage(6), support: null }));
    expect(passages()).toEqual(ALL);
    expect(header()).toBe("p. 6 · matched page · wording: supported");
    expect(dialog().querySelector("[data-matched]")!.closest("article")!.dataset.index).toBe("4");
    expect(usePaperStore().selected[FACTORY]).toBe(4);
    expect(scroll.to).toHaveBeenCalled();
    expect(vi.mocked(scroll.to).mock.lastCall![0].top).toBe(800);
    expect(reasons()).toEqual([]);
  });

  it("still says a whole page is not quotable, beside the marker", async () => {
    vi.stubGlobal("fetch", paperServer({ ...PAPER, source: "pages", passages: PAPER.passages.map((passage, index) => ({ ...passage, page: index + 1, quotable: false })) }));
    await overlay(card({ passage: onPage(3) }));
    const block = dialog().querySelector('article[data-index="2"]')!;
    expect(header()).toContain("p. 3 · matched page");
    expect(said(block)).toContain("Whole page; not quotable");
  });

  it("gives the Corpus reader its place and its selection back when it closes", async () => {
    const { pinia } = await overlay(card({ passage: onPage(6) }), false, (store) => {
      store.select(FACTORY, 1);
      store.remember(FACTORY, 120);
    });
    const store = usePaperStore(pinia);
    expect(store.selected[FACTORY]).toBe(4);
    store.remember(FACTORY, 800);
    named("Close")!.click();
    await settled();
    expect([store.selected[FACTORY], store.scrollTop[FACTORY]]).toEqual([1, 120]);
  });

  it("opens there on a paper already loaded", async () => {
    await overlay(card({ passage: onPage(6) }), false, (store) => (store.entries[FACTORY] = { state: "ready", payload: PAPER, problem: null }));
    expect(header()).toContain("matched page");
    expect(vi.mocked(scroll.to).mock.lastCall![0].top).toBe(800);
  });

  it("keeps the page's first passage shown when it is a short one", async () => {
    await overlay(card({ passage: onPage(6) }), false, () => (useConnectionStore().minPassageChars = 60));
    expect(passages()).toEqual(["1", "2", "3", "4"]);
    dialog().querySelector<HTMLElement>('article[data-index="1"]')!.click();
    await settled();
    expect(passages()).toContain("4");
  });

  it("opens the start and says so when the paper no longer has the page", async () => {
    await overlay(card({ passage: onPage(9) }));
    expect(passages()).toEqual(ALL);
    expect(dialog().querySelector("[data-matched]")).toBeNull();
    expect(reasons()).toEqual(["This paper no longer has a page 9."]);
    expect(dialog().querySelector("[data-reason-says]")!.getAttribute("role")).toBe("status");
    expect(vi.mocked(scroll.to).mock.calls.filter(([to]) => to.top !== 0)).toEqual([]);
  });

  it("scrolls to the passage once the wait for figures that never answer ends", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      vi.stubGlobal("fetch", withFigures(new Promise(() => undefined)));
      await overlay(card({ passage: onPage(6) }));
      vi.advanceTimersByTime(FIGURES_WAIT_MS);
      await settled();
      expect(vi.mocked(scroll.to).mock.lastCall![0].top).toBe(800);
    } finally {
      vi.useRealTimers();
    }
  });

  it("puts the page's header above a figure drawn before its first passage, and a passage's below", async () => {
    vi.stubGlobal("fetch", withFigures(Promise.resolve(), { ...FIGURE, before: 4 }));
    const order = () => [...dialog().querySelector('article[data-index="4"]')!.querySelectorAll("[data-matched], [data-figure]")].map((found) => (found.hasAttribute("data-matched") ? "header" : "figure"));
    await overlay(card({ passage: onPage(6) }));
    await vi.waitFor(() => expect(order()).toEqual(["header", "figure"]));
    unmountAll();
    await overlay(card({ passage: passageAt(4) }));
    await vi.waitFor(() => expect(order()).toEqual(["figure", "header"]));
  });

  it("leaves the reader's place alone when a paper loaded again holds the page where it was", async () => {
    const { pinia } = await overlay(card({ passage: onPage(6) }));
    vi.mocked(scroll.to).mockClear();
    usePaperStore(pinia).entries[FACTORY] = { state: "ready", payload: { ...PAPER, title: "Loaded again" }, problem: null };
    await vi.waitFor(() => expect(said()).toContain("Loaded again"));
    await settled();
    expect(scroll.to).not.toHaveBeenCalled();
  });

  it("finds the page again in a paper loaded again, and in another page asked for", async () => {
    const passage = ref<OverlayPassage>({ page: 6, index: null, digest: null });
    const { pinia } = await mountWithApp({ setup: () => () => h(PaperOverlay, { citekey: FACTORY, passage: passage.value, description: "Cited.", marker: "here", onClose: () => undefined }) });
    await settled();
    const marked = () => dialog().querySelector("[data-matched]")!.closest("article")!.dataset.index;
    const shorter: PaperPayload = { ...PAPER, passages: PAPER.passages.slice(2) };
    usePaperStore(pinia).entries[FACTORY] = { state: "ready", payload: shorter, problem: null };
    await nextTick();
    await vi.waitFor(() => expect(marked()).toBe("2"));
    passage.value = { page: 4, index: null, digest: null };
    await vi.waitFor(() => expect(marked()).toBe("0"));
  });
});

describe("why the overlay opens a paper from its start", () => {
  beforeEach(() => {
    stubPage();
    vi.stubGlobal("fetch", paperServer());
  });
  afterEach(() => {
    unmountAll();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("says the reason it was given when it opens from the start", async () => {
    await overlay(card({ state: "unchecked", band: null, passage: null, support: null }));
    expect(passages()).toEqual(ALL);
    expect(reasons()).toEqual([UNCHECKED]);
    expect(dialog().querySelector("[data-reason-says]")!.getAttribute("role")).toBe("status");
  });

  it("says nothing of a start before the paper loads", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    await overlay(card({ passage: null }));
    expect(reasons()).toEqual([]);
  });

  it("gives no reason when it opens on a passage, either of the card's", async () => {
    await overlay();
    expect(reasons()).toEqual([]);
    unmountAll();
    const support = { score: 0.88, same_passage: false, passage: { ...passageAt(4), text: null }, passage_known: true, stale: false };
    await overlay(card({ state: "unchecked", passage: null, support }), true);
    expect(passages()).toEqual(["4"]);
    expect(reasons()).toEqual([]);
  });

  it.each([
    ["an unchecked card", { state: "unchecked", passage: null }, UNCHECKED],
    ["an edited sentence", { state: "edited", passage: null }, "This sentence changed since the last check: no passage is matched to it. Showing the paper from its start."],
    ["no matching passage", { passage: null }, "No passage in this paper shares the sentence's key words. Showing the paper from its start."],
    ["an unreadable source", { note: "no text was extracted" }, "The source cannot be read: no text was extracted. Showing the paper from its start."],
    ["a page", { passage: onPage(6) }, null],
  ] as const)("has a line for %s", (_, fields, line) => {
    expect(startReason(card(fields))).toBe(line);
  });
});
