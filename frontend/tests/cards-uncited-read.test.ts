import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import { getUncitedCards, refileUncited } from "@/api/uncited";
import { bufferKey, buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";
import { useUncitedRuns } from "@/cards/uncited/runs";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT, OPENED } from "./sources-data";
import { button, chip, click, deferred, tearDown, text, view } from "./sources-dom";
import { BARE, CARDS, TEXT, uncited } from "./uncited-data";
import { card, openCard, setUpUncited, shownIds } from "./uncited-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));

const RECT = { x: 0, y: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
const LINE = 100;
let observer: ReturnType<typeof stubResizeObserver>;

async function reading() {
  const mode = ref<Mode>("read");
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

const selected = () => view().state.sliceDoc(view().state.selection.main.from, view().state.selection.main.to);

describe("Uncited cards in Read view", () => {
  beforeEach(() => {
    setUpUncited();
    observer = stubResizeObserver();
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return { ...RECT, top: Number(this.dataset.line ?? 0) * LINE } as DOMRect;
    });
  });
  afterEach(() => {
    tearDown();
    vi.restoreAllMocks();
  });

  it("offers Uncited hidden, re-files a stale report only once shown, and sets each card by its sentence's first line", async () => {
    vi.mocked(getUncitedCards).mockResolvedValueOnce(uncited({ report: "stale" }));
    await reading();
    expect(getUncitedCards).toHaveBeenCalledWith(DRAFT);
    expect(refileUncited).not.toHaveBeenCalled();
    await shownCards();
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(text(document.querySelector('[data-type-chip="Uncited"]'))).toBe("Uncited");
    await chip("in-block", "Uncited");
    expect(shownIds()).toHaveLength(4);
    const groups = [...document.querySelectorAll<HTMLElement>("[data-card-group]")];
    expect(groups.map((group) => [group.getAttribute("aria-label"), group.style.top])).toEqual([
      ["Line 5 · 1", `${5 * LINE}px`],
      ["Line 16 · 1", `${16 * LINE}px`],
      ["Line 22 · 1", `${22 * LINE}px`],
      ["Line 31 · 1", `${31 * LINE}px`],
    ]);
  });

  it("reads every card as edited when the cards were read from other text than Read view shows", async () => {
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ fingerprint: "a".repeat(64) }));
    await reading();
    await shownCards();
    expect(card(BARE).dataset.edited).toBe("true");
  });

  it("switches to Edit view on Edit here, selects the sentence, and clears the claim it took", async () => {
    const { mode, wrapper } = await reading();
    await shownCards();
    await click(button(await openCard(BARE), "Edit here"));
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => expect(selected().replace(/\s+/g, " ")).toBe(CARDS[0]!.sentence));
    expect(wrapper.findComponent(DraftEditor).props("claim")).toBeNull();
  });

  it("selects nothing the editor holds edited, nor a sentence the cards no longer flag", async () => {
    buffers.set(bufferKey(DRAFT, null), { text: TEXT, expect: OPENED });
    const first = await reading();
    await shownCards();
    await click(button(await openCard(BARE), "Edit here"));
    await vi.waitFor(() => expect(document.querySelector(".cm-editor")).not.toBeNull());
    await settle();
    expect(view().state.selection.main.empty).toBe(true);
    expect(first.wrapper.findComponent(DraftEditor).props("claim")).toBeNull();
  });

  it("clears a claim for a sentence the cards no longer flag, selecting nothing", async () => {
    const { wrapper } = await reading();
    await shownCards();
    const held = deferred();
    const served = vi.mocked(fetch).getMockImplementation()!;
    vi.mocked(fetch).mockImplementation((path, init) => (String(path).startsWith("/api/draft/text?") ? held.promise.then(() => served(path, init)) : served(path, init)));
    await click(button(await openCard(BARE), "Edit here"));
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: CARDS.filter((one) => one.id !== BARE) }));
    useUncitedRuns().finished[DRAFT] = 1;
    await settle();
    held.done();
    await vi.waitFor(() => expect(document.querySelector(".cm-editor")).not.toBeNull());
    await settle();
    expect(view().state.selection.main.empty).toBe(true);
    expect(wrapper.findComponent(DraftEditor).props("claim")).toBeNull();
  });

  it("says nothing of a claim for a sentence the cards no longer flag", async () => {
    const { mode } = await reading();
    await shownCards();
    const handed = button(await openCard(BARE), "Edit here");
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: CARDS.filter((one) => one.id !== BARE) }));
    handed.click();
    useUncitedRuns().finished[DRAFT] = 1;
    await settle();
    await vi.waitFor(() => expect(document.querySelector(".cm-editor")).not.toBeNull());
    await settle();
    expect(mode.value).toBe("edit");
    expect(view().state.selection.main.empty).toBe(true);
    expect(document.querySelector("[data-uncited-messages]")).toBeNull();
  });

  it("takes its own claim alone: the Source cards say nothing of it", async () => {
    await reading();
    await shownCards();
    await click(button(await openCard(BARE), "Edit here"));
    await vi.waitFor(() => expect(selected().replace(/\s+/g, " ")).toBe(CARDS[0]!.sentence));
    expect(document.querySelector("[data-sources-messages]")).toBeNull();
  });
});
