import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";

import { acceptSources } from "@/api/sources";
import { getVerbatimCards } from "@/api/verbatim";
import { useVerbatimRuns } from "@/cards/verbatim/runs";
import DraftEditor from "@/editor/DraftEditor.vue";
import { useHoldsStore } from "@/stores/holds";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { OVERVIEW } from "./corpus-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, deferred, opened, tearDown, text, view } from "./sources-dom";
import { accepted, CARDS, COPIED, keyFor, verbatim } from "./verbatim-data";
import { alert, card, fold, GONE, OFFLINE, openCard, save, setUpVerbatim, shownIds } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));
vi.mock("@/paper/PaperOverlay.vue", () => ({
  __esModule: true,
  default: defineComponent({
    name: "PaperOverlay",
    props: ["citekey", "passage", "description", "marker"],
    emits: ["close"],
    setup: (props, { emit, slots }) => () => h("div", { "data-overlay": JSON.stringify(props) }, [h("button", { onClick: () => emit("close") }, "Close"), slots.footer?.()]),
  }),
}));

let observer: ReturnType<typeof stubResizeObserver>;
const overlay = () => document.querySelector<HTMLElement>("[data-overlay]");
const selected = () => view().state.sliceDoc(view().state.selection.main.from, view().state.selection.main.to);

async function reading() {
  const mode = ref<Mode>("read");
  const mounted = await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: mode.value, onMode: (next: Mode) => (mode.value = next) }) });
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  await settle();
  await vi.waitFor(() => expect(document.querySelector("[data-read] p")).not.toBeNull());
  await settle();
  await click(document.querySelector<HTMLElement>("[data-cards-hide]")!);
  observer.resize(document.querySelector("[data-read-side] [data-cards]")!.parentElement!, 1000);
  await settle();
  return { ...mounted, mode };
}

async function sees(id: string): Promise<HTMLElement> {
  await click(button(await openCard(id), "See source"));
  await vi.waitFor(() => expect(overlay()).not.toBeNull());
  return overlay()!;
}

describe("Verbatim cards in Read view", () => {
  beforeEach(() => {
    setUpVerbatim();
    observer = stubResizeObserver();
  });
  afterEach(tearDown);

  it("shows the same passages with no Quote it, open or closed", async () => {
    await reading();
    expect(new Set(shownIds())).toEqual(new Set(["copied", "bare", "gapped", "near", "restated"]));
    expect(buttons(await openCard("copied")).slice(1)).toEqual(["See source", "Accept", "Rephrase"]);
    expect(card("copied").querySelector("[data-no-quote]")).toBeNull();
    expect(buttons(await fold("copied")).slice(1)).toEqual(["See source"]);
  });

  it("shows every card edited when the cards were read from other text than Read view shows", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ fingerprint: "a".repeat(64) }));
    await reading();
    expect(card("copied").dataset.edited).toBe("true");
  });

  it("keeps Rephrase off while the agent holds the draft, and says why where the page's own line is hidden", async () => {
    const { mode } = await reading();
    useHoldsStore().elsewhere[DRAFT] = true;
    await settle();
    const rephrase = button(await openCard("copied"), "Rephrase");
    expect([rephrase.getAttribute("aria-disabled"), rephrase.getAttribute("aria-describedby")]).toEqual(["true", "draft-held"]);
    await click(rephrase);
    const over = button(await sees("copied"), "Rephrase");
    await click(over);
    expect(text(document.getElementById(over.getAttribute("aria-describedby")!))).toBe("The agent is writing this draft. Take it back to edit it.");
    expect([mode.value, overlay() === null]).toEqual(["read", false]);
  });

  it("hands Rephrase over to Edit view, which selects the passage", async () => {
    const { mode, wrapper } = await reading();
    await click(button(await openCard("copied"), "Rephrase"));
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => expect(selected()).toBe(COPIED));
    expect(wrapper.findComponent(DraftEditor).props("claim")).toBeNull();
  });

  it("clears a claim for a passage no longer flagged, selecting nothing and saying so", async () => {
    const { wrapper } = await reading();
    const held = deferred();
    const served = vi.mocked(fetch).getMockImplementation()!;
    vi.mocked(fetch).mockImplementation((path, init) => (String(path).startsWith("/api/draft/text?") ? held.promise.then(() => served(path, init)) : served(path, init)));
    await click(button(await openCard("copied"), "Rephrase"));
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: CARDS.slice(1) }));
    useVerbatimRuns().finished[DRAFT] = 1;
    await settle();
    held.done();
    await vi.waitFor(() => expect(document.querySelector(".cm-editor")).not.toBeNull());
    await settle();
    expect(view().state.selection.main.empty).toBe(true);
    expect(wrapper.findComponent(DraftEditor).props("claim")).toBeNull();
    expect(text(alert())).toBe("The passage is no longer at that line; find it in the cards.");
  });

  it("selects nothing for a claim whose passage was read from other text", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ fingerprint: "a".repeat(64) }));
    const claimed = vi.fn();
    await opened({ draft: DRAFT, claim: { type: "Verbatim", id: keyFor(CARDS[0]!) }, onClaimed: claimed });
    await vi.waitFor(() => expect(claimed).toHaveBeenCalled());
    expect(view().state.selection.main.empty).toBe(true);
  });
});

describe("the Verbatim cards' See source", () => {
  beforeEach(() => {
    setUpVerbatim();
    observer = stubResizeObserver();
  });
  afterEach(tearDown);

  it("opens the paper on the passage, and closes", async () => {
    await opened();
    const seen = await sees("copied");
    expect(JSON.parse(seen.dataset.overlay!)).toEqual({
      citekey: OVERVIEW,
      passage: CARDS[0]!.passage,
      description: `Line 7: “${COPIED}”`,
      marker: "p. 5 · copied",
    });
    expect(buttons(seen)).toEqual(["Close", "Accept", "Rephrase"]);
    await click(button(seen, "Close"));
    expect(overlay()).toBeNull();
  });

  it("opens the whole paper where the core names no passage, from a closed row", async () => {
    await opened();
    await chip("cited", "Verbatim");
    await click(button(await fold("cited"), "See source"));
    await vi.waitFor(() => expect(overlay()).not.toBeNull());
    expect(JSON.parse(overlay()!.dataset.overlay!).passage).toBeNull();
  });

  it("accepts from the overlay, closing it", async () => {
    await opened();
    await click(button(await sees("copied"), "Accept"));
    expect(overlay()).toBeNull();
    expect(acceptSources).toHaveBeenCalledWith(DRAFT, ["a-copied"]);
  });

  it("rephrases from the overlay, closing it", async () => {
    await opened();
    await click(button(await sees("copied"), "Rephrase"));
    expect(overlay()).toBeNull();
    await vi.waitFor(() => expect(selected()).toBe(COPIED));
  });

  it("rephrases a passage that only moved while the overlay was open, not the other section's copy now at its line", async () => {
    await opened();
    const seen = await sees("copied");
    const elsewhere = { ...CARDS[0]!, agenda_ids: ["a-elsewhere"], span: CARDS[1]!.span };
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: [elsewhere, { ...CARDS[0]!, line: 9 }] }));
    useVerbatimRuns().finished[DRAFT] = 1;
    await settle();
    await click(button(seen, "Rephrase"));
    await vi.waitFor(() => expect(selected()).toBe(COPIED));
    expect(alert()).toBeNull();
  });

  it("rephrases the passage it holds when a failed read left no cards, not saying it changed", async () => {
    await opened();
    const seen = await sees("copied");
    vi.mocked(getVerbatimCards).mockRejectedValue(GONE);
    await save();
    expect(shownIds()).toEqual([]);
    await click(button(seen, "Rephrase"));
    await vi.waitFor(() => expect(selected()).toBe(COPIED));
    expect(text(alert())).toBe(OFFLINE);
  });

  it("rephrases the very copy chosen of two in one section", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: [{ ...CARDS[0]!, line: 16, span: CARDS[1]!.span }, CARDS[0]!] }));
    await opened();
    const chosen = document.querySelector<HTMLElement>(`[data-verbatim-card="${keyFor(CARDS[0]!)}"]`)!;
    if (!button(chosen, "Rephrase")) await click(chosen.querySelector<HTMLElement>("[data-row-toggle]")!);
    await click(button(chosen, "Rephrase"));
    expect(selected()).toBe(COPIED);
  });

  it("says there is nothing to rephrase when the passage went while the overlay was open, and selects nothing", async () => {
    await opened();
    const seen = await sees("copied");
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: CARDS.slice(1) }));
    useVerbatimRuns().finished[DRAFT] = 1;
    await settle();
    await click(button(seen, "Rephrase"));
    expect(overlay()).toBeNull();
    expect(text(alert())).toBe("The passage changed; there is nothing to rephrase.");
    expect(view().state.selection.main.empty).toBe(true);
  });

  it("offers nothing to judge on a passage already accepted", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: accepted("copied") }));
    await opened();
    await chip("accepted", "Verbatim");
    expect(buttons(await sees("copied"))).toEqual(["Close"]);
    expect(text(overlay())).not.toContain("Accept");
  });
});
