import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h } from "vue";

import type { PdfPayload } from "@/api/generated/corpus/pdf";
import * as api from "@/api/paperPdf";
import { usePaperStore } from "@/stores/paper";

import { unmountAll } from "./helpers";
import { articles, FACTORY, INTEROP, OVERVIEW, PAPERS, reader, settle, stubPage, SYNC, text } from "./paper-dom";
import { card, overlay, paperServer } from "./source-overlay-data";

const pdf = vi.hoisted(() => ({ props: {} as Record<string, unknown> }));
vi.mock("@/paper/PaperPdf.vue", () => ({
  __esModule: true,
  default: defineComponent({
    props: ["citekey", "payload", "blob", "changed", "start", "cited"],
    setup: (props) => ((pdf.props = props), () => h("div", { "data-paper-pdf": "" })),
  }),
}));
vi.mock("@/api/paperPdf", () => ({ getAt: vi.fn(), getCited: vi.fn(), getPdf: vi.fn(), getPdfInfo: vi.fn() }));

const GONE = "The PDF is no longer where it was at the last sync.";
const info = (fields: Partial<PdfPayload> = {}): PdfPayload => ({ verb: "corpus pdf", command: "c", version: "1", notes: [], citekey: OVERVIEW, path: "/p.pdf", reason: null, changed: false, stamp: "1-1", ...fields }) as PdfPayload;
const tab = (name: string) => [...document.querySelectorAll<HTMLElement>('[data-view-switch] [role="tab"]')].find((each) => each.textContent!.trim() === name)!;

async function press(name: string): Promise<void> {
  tab(name).dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
  await vi.dynamicImportSettled();
  await settle();
}

beforeEach(() => {
  stubPage();
  vi.mocked(api.getPdfInfo).mockResolvedValue(info());
  vi.mocked(api.getPdf).mockResolvedValue(new Blob(["%PDF"]));
});
afterEach(() => {
  unmountAll();
  vi.clearAllMocks();
});

describe("the reader's Text | PDF switch", () => {
  it("opens in Text, and asks for the bytes on the first press of PDF, once", async () => {
    await reader();
    await vi.dynamicImportSettled();
    expect(tab("Text").getAttribute("aria-selected")).toBe("true");
    expect(api.getPdf).not.toHaveBeenCalled();
    await press("PDF");
    expect(document.querySelector("[data-paper-pdf]")).not.toBeNull();
    expect(articles()).toEqual([]);
    expect(text()).not.toContain("Select a passage first");
    await press("Text");
    expect(articles()).toHaveLength(3);
    await press("PDF");
    expect(api.getPdf).toHaveBeenCalledTimes(1);
  });

  it("greys out PDF and says why there is none", async () => {
    vi.mocked(api.getPdfInfo).mockResolvedValue(info({ path: null, reason: GONE }));
    await reader();
    await vi.dynamicImportSettled();
    await settle();
    expect(tab("PDF").getAttribute("aria-disabled")).toBe("true");
    expect(text()).toContain(GONE);
    await press("PDF");
    expect(api.getPdf).not.toHaveBeenCalled();
    expect(articles()).toHaveLength(3);
  });

  it("greys out PDF when the server cannot say where it is", async () => {
    vi.mocked(api.getPdfInfo).mockRejectedValue(new TypeError("down"));
    await reader();
    await vi.dynamicImportSettled();
    await settle();
    expect(tab("PDF").getAttribute("aria-disabled")).toBe("true");
    expect(text()).toContain("The PDF could not be looked up.");
  });

  it("offers the PDF of a paper with no passages", async () => {
    await reader(INTEROP);
    await vi.dynamicImportSettled();
    await settle();
    await press("PDF");
    expect(pdf.props).toMatchObject({ citekey: INTEROP, start: 1, cited: null });
    expect(text()).not.toContain("No passages to show");
  });

  it("is not there for a paper that could not load", async () => {
    await reader(SYNC);
    expect(document.querySelector("[data-view-switch]")).toBeNull();
  });

  it("opens the PDF at the page being read, and says when it changed", async () => {
    vi.mocked(api.getPdfInfo).mockResolvedValue(info({ changed: true }));
    await reader();
    await vi.dynamicImportSettled();
    usePaperStore().remember(OVERVIEW, 300, { index: 2, part: 0 });
    await settle();
    await press("PDF");
    expect(pdf.props).toMatchObject({ start: 2, changed: true });
  });

  it("goes back to Text for another paper", async () => {
    const { key } = await reader();
    await vi.dynamicImportSettled();
    await press("PDF");
    key.value = INTEROP;
    await settle();
    expect(document.querySelector("[data-paper-pdf]")).toBeNull();
  });

  it("does not show a paper's bytes that arrive after another was opened", async () => {
    let arrive: (blob: Blob) => void = () => undefined;
    vi.mocked(api.getPdf).mockReturnValueOnce(new Promise((done) => (arrive = done)));
    const { key } = await reader();
    await vi.dynamicImportSettled();
    await press("PDF");
    expect(text()).toContain("Loading the PDF…");
    key.value = INTEROP;
    await settle();
    arrive(new Blob(["old"]));
    await settle();
    const fresh = new Blob(["new"]);
    vi.mocked(api.getPdf).mockResolvedValue(fresh);
    await press("PDF");
    expect(pdf.props.blob).toStrictEqual(fresh);
    expect(api.getPdf).toHaveBeenLastCalledWith(INTEROP);
  });

  it("forgets a failure, and a place, that arrive after another paper was opened", async () => {
    let fail: (error: Error) => void = () => undefined;
    let place: (found: PdfPayload) => void = () => undefined;
    vi.mocked(api.getPdf).mockReturnValueOnce(new Promise((_, no) => (fail = no)));
    const { key } = await reader();
    await vi.dynamicImportSettled();
    await press("PDF");
    vi.mocked(api.getPdfInfo).mockReturnValueOnce(new Promise((done) => (place = done))).mockResolvedValue(info({ path: null, reason: GONE }));
    key.value = INTEROP;
    await settle();
    fail(new TypeError("late"));
    usePaperStore().entries[INTEROP] = { state: "ready", payload: { ...PAPERS[INTEROP]! }, problem: null };
    await settle();
    place(info());
    await settle();
    expect(tab("PDF").getAttribute("aria-disabled")).toBe("true");
    expect(text()).not.toContain("The PDF could not load.");
  });

  it("says when the bytes could not load, and tries again", async () => {
    vi.mocked(api.getPdf).mockRejectedValueOnce(new TypeError("down"));
    await reader();
    await vi.dynamicImportSettled();
    await press("PDF");
    expect(text()).toContain("The PDF could not load.");
    [...document.querySelectorAll("button")].find((each) => each.textContent!.trim() === "Try again")!.click();
    await settle();
    expect(document.querySelector("[data-paper-pdf]")).not.toBeNull();
  });

  it("looks again once the paper was read again", async () => {
    await reader();
    await vi.dynamicImportSettled();
    usePaperStore().entries[OVERVIEW] = { state: "ready", payload: { ...PAPERS[OVERVIEW]! }, problem: null };
    await settle();
    await vi.waitFor(() => expect(api.getPdfInfo).toHaveBeenCalledTimes(2));
  });

  const again = async () => {
    usePaperStore().entries[OVERVIEW] = { state: "ready", payload: { ...PAPERS[OVERVIEW]! }, problem: null };
    await vi.waitFor(() => expect(api.getPdfInfo).toHaveBeenCalledTimes(2));
    await settle();
  };

  it.each([
    ["the same file", () => Promise.resolve(info())],
    ["no answer", () => Promise.reject(new TypeError("down"))],
  ])("keeps the open PDF where it is after a job read the paper again, with %s", async (_, answer) => {
    await reader();
    await vi.dynamicImportSettled();
    await press("PDF");
    const shown = document.querySelector("[data-paper-pdf]");
    vi.mocked(api.getPdfInfo).mockImplementationOnce(answer);
    await again();
    expect(document.querySelector("[data-paper-pdf]")).toBe(shown);
    expect(api.getPdf).toHaveBeenCalledTimes(1);
  });

  it("loads the PDF again when a job found another file", async () => {
    await reader();
    await vi.dynamicImportSettled();
    await press("PDF");
    vi.mocked(api.getPdfInfo).mockResolvedValueOnce(info({ stamp: "9-9" }));
    await again();
    expect(api.getPdf).toHaveBeenCalledTimes(2);
    expect(document.querySelector("[data-paper-pdf]")).not.toBeNull();
  });
});

describe("a card's paper shown as its PDF", () => {
  beforeEach(() => vi.stubGlobal("fetch", paperServer()));

  it("names the cited passage and its page", async () => {
    await overlay();
    await vi.dynamicImportSettled();
    await press("PDF");
    expect(pdf.props).toMatchObject({ citekey: FACTORY, start: 4, cited: 2 });
    expect(text()).not.toContain("Show the passage before");
  });

  it("names no passage when the card gives only a page", async () => {
    await overlay(card({ passage: { page: 6, text: null, digest: null, index: null, count: 6 }, support: null }));
    await vi.dynamicImportSettled();
    await press("PDF");
    expect(pdf.props).toMatchObject({ start: 6, cited: null });
  });
});
