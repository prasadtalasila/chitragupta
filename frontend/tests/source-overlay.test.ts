import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, nextTick, ref } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import type { SourceCard } from "@/api/generated/review/sources";
import SourceOverlay from "@/paper/SourceOverlay.vue";
import { useConnectionStore } from "@/stores/connection";
import { usePaperStore } from "@/stores/paper";

import { mountWithApp, unmountAll } from "./helpers";
import { FACTORY, stubPage } from "./paper-dom";
import { card, dialog, overlay, PAPER, paperServer, passageAt, passages, said, same, named, settled, TEXTS } from "./source-overlay-data";

const header = () => said(dialog().querySelector("[data-matched]"));

async function press(name: string): Promise<void> {
  named(name)!.click();
  await settled();
  await vi.waitFor(() => expect(said()).not.toContain("Finding the passage…"));
}

describe("See source's overlay on the cited paper", () => {
  beforeEach(() => {
    stubPage();
    vi.stubGlobal("fetch", paperServer());
  });
  afterEach(() => {
    unmountAll();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("opens on the matched passage alone, found by its digest, with its header and the cited sentence", async () => {
    await overlay();
    expect(dialog().getAttribute("role")).toBe("dialog");
    expect(said(dialog().querySelector("h2"))).toBe(`${FACTORY} · A Digital Twin on the Factory Floor · p. 4`);
    expect(said()).toContain("Cited at line 14: “Most surveyed systems were described as twins but are very often considered shadows.”");
    expect(passages()).toEqual(["2"]);
    expect(header()).toBe("p. 4 · matched passage · wording: supported · entailment 0.97");
    expect(said(dialog().querySelector("[data-matched]")!.closest("article"))).toContain(TEXTS[2]);
    expect(usePaperStore().selected[FACTORY]).toBe(2);
  });

  it("starts focus on its title, not on the Accept drawn before the paper, and gives it back to the opener on closing", async () => {
    const open = ref(false);
    const accept = vi.fn();
    const mounted = await mountWithApp({ setup: () => () => [h("button", { id: "opener" }, "See source"), open.value ? h(SourceOverlay, { card: card({ state: "weak" }), onAccept: accept, onClose: () => (open.value = false) }) : null] });
    document.querySelector<HTMLElement>("#opener")!.focus();
    open.value = true;
    await settled();
    expect(named("Accept")).toBeDefined();
    expect(document.activeElement).toBe(dialog().querySelector("h2"));
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(accept).not.toHaveBeenCalled();
    open.value = false;
    await settled();
    await vi.waitFor(() => expect(document.activeElement!.id).toBe("opener"));
    mounted.wrapper.unmount();
  });

  it("adds one neighbouring passage per click before and after, and drops each button at the paper's ends", async () => {
    await overlay(card({ passage: passageAt(1) }));
    await press("▲ Show the passage before");
    expect(passages()).toEqual(["0", "1"]);
    expect(named("▲ Show the passage before")).toBeUndefined();
    await press("▼ Show the passage after");
    expect(passages()).toEqual(["0", "1", "2"]);
    for (let click = 0; click < 3; click++) await press("▼ Show the passage after");
    expect(passages()).toEqual(["0", "1", "2", "3", "4", "5"]);
    expect(named("▼ Show the passage after")).toBeUndefined();
  });

  it("finds the passage by its digest when the paper moved it, and never trusts the index alone", async () => {
    await overlay(card({ passage: passageAt(2, 4) }));
    expect(passages()).toEqual(["2"]);
  });

  it("switches the same reader to the whole paper, still highlighting and scrolled to the passage", async () => {
    const { wrapper } = await overlay();
    const scrolled = vi.spyOn(HTMLElement.prototype, "scrollTo");
    await press("Open whole paper");
    expect(passages()).toEqual(["0", "1", "2", "3", "4", "5"]);
    expect(header()).toBe("p. 4 · matched passage · wording: supported · entailment 0.97");
    expect(named("▲ Show the passage before")).toBeUndefined();
    expect(named("Open whole paper")).toBeUndefined();
    expect(scrolled).toHaveBeenCalled();
    expect(wrapper.exists()).toBe(true);
  });

  it("leaves the entailment out when support scored another passage, and opens that passage from its note", async () => {
    const other = { ...passageAt(4), text: null };
    await overlay(card({ band: "weak", state: "weak", support: { score: 0.88, same_passage: false, passage: other, passage_known: true, stale: false } }));
    expect(header()).toBe("p. 4 · matched passage · wording: weak");
    expect(said(dialog().querySelector("[data-support-says]"))).toBe("The 0.88 is for a different passage, on p. 6, which the entailment model chose. Open p. 6");
    await press("Open p. 6");
    expect(passages()).toEqual(["4"]);
    expect(header()).toBe("p. 6 · the passage support scored · entailment 0.88");
    expect(dialog().querySelector("[data-support-says]")).toBeNull();
    expect(said(dialog().querySelector("h2"))).toBe(`${FACTORY} · A Digital Twin on the Factory Floor · p. 6`);
  });

  it("opens on the scored passage when the card's own link asked for it", async () => {
    const other = { ...passageAt(4), text: null };
    await overlay(card({ support: { score: 0.88, same_passage: false, passage: other, passage_known: true, stale: false } }), true);
    expect(passages()).toEqual(["4"]);
  });

  it("omits the entailment with no score, a stale one, or one for an unrecorded passage", async () => {
    await overlay(card({ support: null }));
    expect(header()).toBe("p. 4 · matched passage · wording: supported");
    unmountAll();
    await overlay(card({ support: { ...same(0.5), stale: true } }));
    expect(header()).toBe("p. 4 · matched passage · wording: supported");
    unmountAll();
    await overlay(card({ band: null, support: { score: 0.5, same_passage: false, passage: null, passage_known: false, stale: false } }));
    expect(header()).toBe("p. 4 · matched passage");
    expect(said(dialog().querySelector("[data-support-says]"))).toBe("The support report does not record which passage its 0.50 is for. Run support again to see.");
  });

  it("says the paper was re-parsed when the digest is gone, and offers the whole paper from its start", async () => {
    await overlay(card({ passage: { ...passageAt(2), digest: "0".repeat(64), index: null } }));
    expect(said(dialog().querySelector("[data-gone]"))).toBe("The paper was re-parsed; this passage is no longer in it.");
    expect(passages()).toEqual([]);
    expect(dialog().querySelector("[data-matched]")).toBeNull();
    await press("Open whole paper");
    expect(passages()).toEqual(["0", "1", "2", "3", "4", "5"]);
    expect(dialog().querySelector("[data-matched]")).toBeNull();
  });

  it("opens the whole paper at its start with no passage, a page-only one, or an unreadable source", async () => {
    await overlay(card({ passage: null }), false, (store) => store.remember(FACTORY, 300));
    expect(passages()).toEqual(["0", "1", "2", "3", "4", "5"]);
    expect(dialog().querySelector<HTMLElement>('[role="feed"]')!.parentElement!.scrollTop).toBe(0);
    expect(named("Open whole paper")).toBeUndefined();
    expect(said(dialog().querySelector("h2"))).toBe(`${FACTORY} · A Digital Twin on the Factory Floor`);
    unmountAll();
    await overlay(card({ passage: { ...passageAt(2), text: null, digest: null, index: null } }));
    expect(passages()).toEqual(["0", "1", "2", "3", "4", "5"]);
    unmountAll();
    await overlay(card({ note: "the PDF could not be read" }));
    expect(passages()).toEqual(["0", "1", "2", "3", "4", "5"]);
    expect(dialog().querySelector("[data-matched]")).toBeNull();
  });

  it("says it is finding the passage until the paper loads", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    await overlay();
    expect(said()).toContain("Loading the paper…");
    expect(passages()).toEqual([]);
  });

  it("keeps only the answer for the paper loaded last", async () => {
    const { pinia } = await overlay();
    const store = usePaperStore(pinia);
    const moved: PaperPayload = { ...PAPER, passages: [PAPER.passages[2]!, ...PAPER.passages.slice(0, 2)] };
    store.entries[FACTORY] = { state: "ready", payload: { ...PAPER }, problem: null };
    await nextTick();
    store.entries[FACTORY] = { state: "ready", payload: moved, problem: null };
    await vi.waitFor(() => expect(passages()).toEqual(["0"]));
    expect(store.selected[FACTORY]).toBe(0);
  });

  it("closes on Escape, gives focus back to what opened it, and leaves the Corpus reader's place as it was", async () => {
    const { opener, closed, pinia } = await overlay(card(), false, (store) => {
      store.select(FACTORY, 5);
      store.remember(FACTORY, 120);
    });
    const store = usePaperStore(pinia);
    expect(store.selected[FACTORY]).toBe(2);
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settled();
    expect(closed).toHaveBeenCalled();
    expect(document.querySelector("[data-source-overlay]")).toBeNull();
    expect(document.activeElement).toBe(opener);
    expect(store.selected[FACTORY]).toBe(5);
    expect(store.scrollTop[FACTORY]).toBe(120);
  });

  it("closes from its ✕ and forgets a selection it made where there was none", async () => {
    const { closed, pinia } = await overlay();
    named("Close")!.click();
    await settled();
    expect(closed).toHaveBeenCalled();
    expect(usePaperStore(pinia).selected[FACTORY]).toBeUndefined();
    expect(usePaperStore(pinia).scrollTop[FACTORY]).toBeUndefined();
  });

  it("starts again from the passage alone when a reload finds it elsewhere, never past the paper's ends", async () => {
    const { pinia } = await overlay();
    await press("▼ Show the passage after");
    await press("▼ Show the passage after");
    expect(passages()).toEqual(["2", "3", "4"]);
    const shorter: PaperPayload = { ...PAPER, passages: PAPER.passages.slice(2, 4) };
    usePaperStore(pinia).entries[FACTORY] = { state: "ready", payload: shorter, problem: null };
    await vi.waitFor(() => expect(passages()).toEqual(["0"]));
    expect(named("▼ Show the passage after")).toBeDefined();
  });

  it("keeps a short matched passage in the whole paper after another passage is chosen", async () => {
    const { pinia } = await overlay(card({ passage: passageAt(5) }), false, () => (useConnectionStore().minPassageChars = 60));
    usePaperStore(pinia);
    await press("Open whole paper");
    expect(passages()).toEqual(["1", "2", "3", "5"]);
    dialog().querySelector<HTMLElement>('article[data-index="1"]')!.click();
    await settled();
    expect(passages()).toContain("5");
  });

  it("shows none of the Corpus page's selection as current, and keeps its short-passage choice to itself", async () => {
    const { closed, pinia } = await overlay(card({ passage: null }), false, (store) => {
      store.select(FACTORY, 3);
      useConnectionStore().minPassageChars = 60;
    });
    const store = usePaperStore(pinia);
    expect(dialog().querySelector('article[aria-current="true"]')).toBeNull();
    dialog().querySelector<HTMLButtonElement>('[aria-label="Show short passages"]')!.click();
    await settled();
    expect(passages()).toEqual(["0", "1", "2", "3", "4", "5"]);
    named("Close")!.click();
    await settled();
    expect(closed).toHaveBeenCalled();
    expect(store.showShort[FACTORY]).toBeUndefined();
    expect(store.selected[FACTORY]).toBe(3);
  });

  it("hands the Corpus reader's place on intact when one overlay replaces another", async () => {
    const shown = ref<SourceCard | null>(null);
    const { pinia } = await mountWithApp({ setup: () => () => (shown.value ? h(SourceOverlay, { key: shown.value.id, card: shown.value, onClose: () => undefined }) : null) });
    const store = usePaperStore(pinia);
    store.select(FACTORY, 5);
    shown.value = card();
    await vi.waitFor(() => expect(store.selected[FACTORY]).toBe(2));
    shown.value = card({ id: "id-other", passage: passageAt(4) });
    await vi.waitFor(() => expect(passages()).toEqual(["4"]));
    await settled();
    expect(store.selected[FACTORY]).toBe(4);
    shown.value = null;
    await settled();
    expect(store.selected[FACTORY]).toBe(5);
  });

  it("puts a flagged citation's Accept and Rephrase in the footer, and hands them to the card", async () => {
    const accepted = vi.fn();
    const rephrased = vi.fn();
    const weak = card({ band: "weak", state: "weak" });
    await mountWithApp({ setup: () => () => h(SourceOverlay, { card: weak, onClose: () => undefined, onAccept: accepted, onRephrase: rephrased }) });
    await settled();
    await vi.waitFor(() => expect(said()).not.toContain("Finding the passage…"));
    const footer = dialog().querySelector("[data-overlay-footer]")!;
    expect([...footer.querySelectorAll("button")].map((button) => button.textContent!.trim())).toEqual(["Accept", "Rephrase"]);
    named("Accept")!.click();
    named("Rephrase")!.click();
    expect(accepted).toHaveBeenCalledOnce();
    expect(rephrased).toHaveBeenCalledOnce();
  });

  it("gives a supported citation no footer", async () => {
    await overlay();
    expect(dialog().querySelector("[data-overlay-footer]")).toBeNull();
  });
});
