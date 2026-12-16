import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import { cardsKey } from "@/cards/state";

import { all, chord, click, HEAD, kind, marks, menu, MENU, notes, one, panel, press, row, rowIds, scroller, texts, unmountEach } from "./cards-data";
import { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";

const LIST = '[aria-label="Cards"]';

describe("the card panel, laid out and hidden", () => {
  beforeEach(() => vi.stubGlobal("innerWidth", 1440));

  afterEach(() => {
    unmountEach();
    document.body.innerHTML = "";
    localStorage.clear();
  });

  it("sets each card level with its words on a wide panel, pushing a card down below the one above, and follows the scroll", async () => {
    const observer = stubResizeObserver();
    const heights = vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(100);
    const rows = notes();
    panel([kind("Notes", rows), kind("Marks", marks())]);
    await settle();
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
    expect(document.querySelector("[data-cards][data-wide]")).not.toBeNull();
    expect(all("[data-card-group]").map((group) => group.style.top)).toEqual(["20px", "200px", "400px"]);
    heights.mockReturnValue(300);
    observer.resize(one("[data-card-group]"), 300);
    await settle();
    expect(all("[data-card-group]").map((group) => group.style.top)).toEqual(["20px", "328px", "636px"]);
    rows.value = [row("n1", 1)];
    await settle();
    expect(all("[data-card-group]").map((group) => group.style.top)).toEqual(["20px", "400px"]);
    scroller.scrollTop = 40;
    scroller.dispatchEvent(new Event("scroll"));
    await settle();
    expect(one('[aria-label="Cards"]').style.transform).toBe("translateY(-40px)");
  });

  it("starts the cards under the column's header, each level with its words below it", async () => {
    const observer = stubResizeObserver();
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(100);
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
    observer.resize(one(HEAD), 320, 50);
    await settle();
    expect(all("[data-card-group]").map((group) => group.style.top)).toEqual(["0px", "150px", "350px"]);
  });

  it("lays out nothing once a wide panel has no rows left", async () => {
    const observer = stubResizeObserver();
    const failed = vi.spyOn(console, "error");
    const rows = notes();
    panel([kind("Notes", rows)]);
    await settle();
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
    rows.value = [];
    await settle();
    expect([document.querySelector("[data-cards]"), failed.mock.calls]).toEqual([null, []]);
  });

  it("folds a wide panel to a strip with the counts, marks the rows' places with dots, and reopens from the strip or a dot", async () => {
    const observer = stubResizeObserver();
    const { dots } = panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
    expect(texts("[data-cards-hide]")).toEqual(["Hide ▸"]);
    expect(one("[data-cards-hide]").getAttribute("aria-keyshortcuts")).toBe("Control+Shift+7");
    await click("[data-cards-hide]");
    expect(document.querySelector("[data-cards]")).toBeNull();
    expect(document.querySelector("[data-cards-head]")).toBeNull();
    expect(document.activeElement).toBe(one("[data-cards-strip]"));
    expect(one("[data-cards-strip]").hasAttribute("aria-label")).toBe(false);
    expect([one("[data-cards-strip]").textContent, texts("[data-cards-strip] [data-count]")]).toEqual(["◂Cards · 431, show the cards: Notes 3, Marks 1", ["3", "1"]]);
    expect(dots.mock.lastCall![0]).toEqual([
      { at: 1, tone: "blue" },
      { at: 2, tone: "blue" },
      { at: 10, tone: "blue" },
      { at: 20, tone: "orange" },
    ]);
    expect(JSON.parse(localStorage.getItem(cardsKey("edit"))!).hidden).toBe(true);
    await click("[data-cards-strip]");
    expect(document.querySelector("[data-cards]")).not.toBeNull();
    expect(document.activeElement).toBe(one("[data-cards-hide]"));
    expect(dots.mock.lastCall![0]).toEqual([]);
    await click("[data-cards-hide]");
    dots.mock.lastCall![1]();
    await settle();
    expect(document.querySelector("[data-cards-strip]")).toBeNull();
  });

  it("hides and shows the panel on Ctrl+Shift+7, while it has rows, and leaves Option+C to the text", async () => {
    panel([kind("Notes", notes())]);
    await settle();
    expect(chord().defaultPrevented).toBe(true);
    await settle();
    expect(document.querySelector(LIST)).toBeNull();
    expect(press({ code: "KeyC", key: "ç", altKey: true }).defaultPrevented).toBe(false);
    chord();
    await settle();
    expect(document.querySelector(LIST)).not.toBeNull();
    unmountEach();
    panel([kind("Notes", ref([]))]);
    expect(chord().defaultPrevented).toBe(false);
  });

  it("is a drawer under the text on a narrow panel, headed by the header, which closes to the header's first two rows", async () => {
    panel([kind("Notes", notes(), ["edit"], { status: () => ({ text: "Notes current", state: "ok" }) }), kind("Marks", marks())]);
    await settle();
    expect(one("[data-cards]").hasAttribute("data-wide")).toBe(false);
    expect(one("[data-cards]").firstElementChild).toBe(one(HEAD));
    expect(one("[data-text]").compareDocumentPosition(one("[data-cards]")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(texts("[data-cards-hide]")).toEqual(["▾ Close"]);
    await click("[data-cards-hide]");
    expect(document.querySelector(LIST)).toBeNull();
    expect(document.querySelector("[data-cards-status]")).toBeNull();
    expect(document.querySelector("[data-cards-strip]")).toBeNull();
    expect(document.activeElement).toBe(one("[data-cards-hide]"));
    expect([texts(`${HEAD} > div > span`), texts(`${HEAD} [data-type-chip]`), texts("[data-cards-hide]")]).toEqual([["Cards · 4"], ["Notes", "Marks"], ["▴ Open"]]);
    await menu();
    expect(document.querySelector(MENU)).not.toBeNull();
    await click("[data-cards-hide]");
    expect(document.querySelector(LIST)).not.toBeNull();
  });

  it("remembers the filters and the hidden state per view", async () => {
    panel([kind("Notes", notes())]);
    await settle();
    await menu();
    await click(`${MENU} [data-chip="bad"]`);
    await click("[data-cards-hide]");
    unmountEach();
    panel([kind("Notes", notes())], "read");
    await settle();
    await click("[data-cards-hide]");
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
    unmountEach();
    panel([kind("Notes", notes())]);
    await settle();
    expect(document.querySelector(LIST)).toBeNull();
    await click("[data-cards-hide]");
    expect(rowIds()).toEqual(["n2"]);
  });
});
