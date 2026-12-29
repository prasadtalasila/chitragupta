import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { PdfPayload } from "@/api/generated/corpus/pdf";
import * as api from "@/api/paperPdf";
import { FIGURES_WAIT_MS } from "@/paper/figures";
import { usePaperStore } from "@/stores/paper";

import { unmountAll } from "./helpers";
import { articles, FACTORY, OVERVIEW, PAPERS, reader, settle, stubPage, text } from "./paper-dom";
import { overlay, paperServer } from "./source-overlay-data";

vi.mock("@/api/paperPdf", () => ({ getAt: vi.fn(), getCited: vi.fn(), getPdf: vi.fn(), getPdfInfo: vi.fn() }));

const GONE = "The PDF is no longer where it was at the last sync.";
const info = (fields: Partial<PdfPayload> = {}): PdfPayload => ({ verb: "corpus pdf", command: "c", version: "1", notes: [], citekey: OVERVIEW, path: "/p.pdf", reason: null, changed: false, stamp: "1-1", ...fields });
const pdfTab = () => [...document.querySelectorAll<HTMLElement>('[data-view-switch] [role="tab"]')].find((each) => each.textContent!.trim() === "PDF")!;

beforeEach(stubPage);
afterEach(() => {
  unmountAll();
  vi.clearAllMocks();
});

describe("draws the passages with what it says of the PDF, which would move them", () => {
  const held = () => {
    let answer!: (found: PdfPayload) => void;
    let fail!: (error: Error) => void;
    vi.mocked(api.getPdfInfo).mockReturnValueOnce(new Promise((done, no) => ([answer, fail] = [done, no])));
    return { answer, fail };
  };

  it("once the lookup answers", async () => {
    const lookup = held();
    await reader();
    await vi.dynamicImportSettled();
    await settle();
    expect(articles()).toEqual([]);
    expect(text()).toContain("Loading the paper…");
    lookup.answer(info({ path: null, reason: GONE }));
    await settle();
    expect(articles()).toHaveLength(3);
    expect(text()).toContain(GONE);
  });

  it("in a focused view too", async () => {
    const lookup = held();
    vi.stubGlobal("fetch", paperServer());
    await overlay();
    await vi.dynamicImportSettled();
    await settle();
    expect(articles()).toEqual([]);
    lookup.answer(info());
    await settle();
    expect(articles()).toHaveLength(1);
  });

  it.each([
    ["cannot be made", new TypeError("down")],
    ["is refused", new Refusal("404", "not in the corpus")],
  ])("at once when the lookup %s", async (_, error) => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      const lookup = held();
      await reader();
      await vi.dynamicImportSettled();
      await settle();
      expect(articles()).toEqual([]);
      lookup.fail(error);
      await settle();
      expect(articles()).toHaveLength(3);
      expect(text()).toContain("The PDF could not be looked up.");
    } finally {
      vi.useRealTimers();
    }
  });

  it("after a bounded wait when the lookup does not answer", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    try {
      held();
      await reader();
      await vi.dynamicImportSettled();
      await settle();
      vi.advanceTimersByTime(FIGURES_WAIT_MS - 1);
      await settle();
      expect(articles()).toEqual([]);
      vi.advanceTimersByTime(1);
      await settle();
      expect(articles()).toHaveLength(3);
    } finally {
      vi.useRealTimers();
    }
  });

  it.each([
    ["has not answered", false],
    ["has answered", true],
  ])("for another paper only on its own answer, when the first one's lookup %s", async (_, first) => {
    const one = held();
    const { key } = await reader();
    await vi.dynamicImportSettled();
    usePaperStore().entries[FACTORY] = { state: "ready", payload: PAPERS[FACTORY]!, problem: null };
    if (first) one.answer(info({ path: null, reason: GONE }));
    await settle();
    const two = held();
    key.value = FACTORY;
    await settle();
    if (!first) one.answer(info({ path: null, reason: GONE }));
    await settle();
    expect(articles()).toEqual([]);
    expect(text()).not.toContain(GONE);
    two.answer(info({ citekey: FACTORY }));
    await settle();
    expect(articles()).toHaveLength(3);
    expect(text()).not.toContain(GONE);
    expect(pdfTab().getAttribute("aria-disabled")).toBeNull();
  });
});
