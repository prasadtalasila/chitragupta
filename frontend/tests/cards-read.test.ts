import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import { getSources, recheckSources } from "@/api/sources";
import { ELSEWHERE, GONE } from "@/cards/sources/context";
import { bufferKey, buffers } from "@/editor/buffers";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { FACTORY, INTEROP, OVERVIEW, SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { by, DRAFT, OPENED, sources, TEXT } from "./sources-data";
import { button, buttons, click, deferred, disk, open, row, section, setUp, shown, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

vi.mock("@/api/coverage", () => ({
  getCandidates: vi.fn(() => new Promise(() => undefined)),
  runCoverage: vi.fn(),
  rejectCandidate: vi.fn(),
  unrejectCandidate: vi.fn(),
}));

const RECT = { x: 0, y: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
const LINE = 100;
let observer: ReturnType<typeof stubResizeObserver>;

async function reading(start: Mode = "read") {
  const mode = ref<Mode>(start);
  const mounted = await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: mode.value, onMode: (next: Mode) => (mode.value = next) }) });
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  await settle();
  await vi.waitFor(() => expect(document.querySelector("[data-read] p")).not.toBeNull());
  await settle();
  return { ...mounted, mode };
}

async function shownCards(): Promise<void> {
  await click(document.querySelector<HTMLElement>("[data-cards-hide]")!);
  observer.resize(document.querySelector("[data-read-side] [data-cards]")!.parentElement!, 1000);
  await settle();
}

describe("Source cards in Read view", () => {
  beforeEach(() => {
    setUp();
    observer = stubResizeObserver();
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return { ...RECT, top: Number(this.dataset.line ?? 0) * LINE } as DOMRect;
    });
  });
  afterEach(() => {
    tearDown();
    vi.restoreAllMocks();
  });

  it("starts hidden, offers Sources only, and names Style as Edit view only", async () => {
    await reading();
    expect(getSources).toHaveBeenCalledWith(DRAFT);
    expect(document.querySelector('[data-read-side] [aria-label="Cards"]')).toBeNull();
    expect(text(document.querySelector("[data-cards-head]"))).toContain("Cards · 4");
    await shownCards();
    expect(text(document.querySelector('[data-type-chip="Sources"]'))).toBe("Sources");
    const style = document.querySelector<HTMLButtonElement>('[data-type-chip="Style"]')!;
    expect([text(style), style.title, style.disabled]).toEqual(["Style", "Edit view only", true]);
    expect(shown()).toEqual([`${SYNC} · p. 2`, `${OVERVIEW} · p. 2`, FACTORY, `${INTEROP} · p. 4`]);
  });

  it("sets each card level with the rendered block that holds its sentence's first line", async () => {
    await reading();
    await shownCards();
    const groups = [...document.querySelectorAll<HTMLElement>("[data-card-group]")];
    expect(groups.map((group) => [group.getAttribute("aria-label"), group.style.top])).toEqual([
      ["Lines 3–4 · 2", `${3 * LINE}px`],
      ["Line 7 · 2", `${6 * LINE}px`],
    ]);
  });

  it("reads every card as edited when the cards were read from other text than Read view shows", async () => {
    vi.mocked(getSources).mockImplementation(async () => sources({ fingerprint: "a".repeat(64) }));
    await reading();
    await shownCards();
    expect(new Set([...document.querySelectorAll("[data-source-card]")].map((found) => found.getAttribute("data-state")))).toEqual(new Set(["edited"]));
    expect(recheckSources).not.toHaveBeenCalled();
  });

  it("places each Coverage card at its heading's rendered line in Read view", async () => {
    const { getCandidates } = await import("@/api/coverage");
    const { candidates } = await import("./coverage-data");
    vi.mocked(getCandidates).mockResolvedValue(candidates());
    await reading();
    await shownCards();
    expect(text(document.querySelector('[data-status-dot="Coverage"]'))).toBe("Coverage current");
    expect([...(await section("Coverage")).querySelectorAll("[data-chip]")].map((found) => text(found))).toEqual(["Open 2", "Done 1"]);
    expect(document.querySelectorAll("[data-coverage-card]").length).toBeGreaterThan(0);
  });

  it("opens See source's overlay over Read view", async () => {
    await reading();
    await shownCards();
    await click(button(row(OVERVIEW), "See source"));
    await vi.waitFor(() => expect(document.querySelector("[data-source-overlay]")).not.toBeNull());
    expect(text(document.querySelector("[data-source-overlay] h2"))).toContain(OVERVIEW);
  });

  it("rephrases from the overlay's footer: it closes and selects the sentence in Edit view", async () => {
    const { mode } = await reading();
    await shownCards();
    await click(button(await open(SYNC), "See source"));
    await vi.waitFor(() => expect(document.querySelector("[data-overlay-footer]")).not.toBeNull());
    await click(button(document.querySelector("[data-overlay-footer]")!, "Rephrase"));
    expect(document.querySelector("[data-source-overlay]")).toBeNull();
    expect(mode.value).toBe("edit");
  });

  it("accepts from the overlay's footer and closes it", async () => {
    await reading();
    await shownCards();
    await click(button(await open(SYNC), "See source"));
    await vi.waitFor(() => expect(document.querySelector("[data-overlay-footer]")).not.toBeNull());
    await click(button(document.querySelector("[data-overlay-footer]")!, "Accept"));
    const { acceptSources } = await import("@/api/sources");
    await vi.waitFor(() => expect(acceptSources).toHaveBeenCalled());
    expect(document.querySelector("[data-source-overlay]")).toBeNull();
  });

  it("switches to Edit view on Rephrase with the cited sentence selected", async () => {
    const { mode } = await reading();
    await shownCards();
    const weak = await open(SYNC);
    expect(buttons(weak)).toContain("Rephrase");
    await click(button(weak, "Rephrase"));
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => {
      const { from, to } = view().state.selection.main;
      expect(view().state.sliceDoc(from, to)).toBe(`A twin keeps its state in step with the asset [@${SYNC}].`);
    });
  });

  it("selects the sentence in the editor beside Read view without switching views", async () => {
    const { mode } = await reading("split");
    const read = document.querySelector("[data-read-side]")!;
    await click(read.querySelector<HTMLElement>("[data-cards-hide]")!);
    const toggle = [...read.querySelectorAll<HTMLElement>("[data-source-card]")].find((found) => found.textContent!.includes(SYNC))!.querySelector<HTMLElement>("[data-row-toggle]")!;
    if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
    await click(button(toggle.closest<HTMLElement>("[data-source-card]")!, "Rephrase"));
    expect(mode.value).toBe("split");
    await vi.waitFor(() => expect(view().state.sliceDoc(view().state.selection.main.from, view().state.selection.main.to)).toBe(`A twin keeps its state in step with the asset [@${SYNC}].`));
  });

  it("switches to Edit view on Rephrase but selects nothing the editor holds edited", async () => {
    buffers.set(bufferKey(DRAFT, null), { text: TEXT, expect: OPENED });
    const { mode } = await reading();
    await shownCards();
    await click(button(await open(SYNC), "Rephrase"));
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => expect(document.querySelector(".cm-editor")).not.toBeNull());
    await settle();
    expect(view().state.selection.main.empty).toBe(true);
  });

  it("selects nothing on Rephrase when the cards read again before Edit view opens no longer cite the sentence", async () => {
    const again = await reading();
    await shownCards();
    const held = deferred();
    const served = vi.mocked(fetch).getMockImplementation()!;
    vi.mocked(fetch).mockImplementation((path, init) => (String(path).startsWith("/api/draft/text?") ? held.promise.then(() => served(path, init)) : served(path, init)));
    await click(button(await open(SYNC), "Rephrase"));
    expect(again.mode.value).toBe("edit");
    vi.mocked(getSources).mockImplementation(async () => sources({ cards: by(SYNC, { id: "id-gone", key: "id-gone:4:0" }) }));
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    await settle();
    held.done();
    await vi.waitFor(() => expect(document.querySelector(".cm-editor")).not.toBeNull());
    await settle();
    expect(view().state.selection.main.empty).toBe(true);
    expect(text(document.querySelector("[data-edit-side] [data-sources-messages] [role=alert]"))).toBe(ELSEWHERE);
  });

  it("says there is nothing to rephrase when the sentence went while the overlay was open in Edit view", async () => {
    await reading("edit");
    await click(button(await open(SYNC), "See source"));
    await vi.waitFor(() => expect(document.querySelector("[data-overlay-footer]")).not.toBeNull());
    vi.mocked(getSources).mockImplementation(async () => sources({ cards: by(SYNC, { id: "id-gone", key: "id-gone:4:0" }) }));
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    await settle();
    await click(button(document.querySelector("[data-overlay-footer]")!, "Rephrase"));
    expect(view().state.selection.main.empty).toBe(true);
    expect(text(document.querySelector("[data-edit-side] [data-sources-messages] [role=alert]"))).toBe(GONE);
  });
});
