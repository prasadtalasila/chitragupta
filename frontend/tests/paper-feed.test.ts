import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import OutlineBody from "@/steps/OutlineBody.vue";
import AppShell from "@/shell/AppShell.vue";
import { useConnectionStore } from "@/stores/connection";
import { usePaperStore } from "@/stores/paper";

import { mountWithApp, OUTLINE, unmountAll } from "./helpers";
import {
  articles,
  FACTORY,
  INTEROP,
  key,
  OVERVIEW,
  PAPERS,
  pickButtons,
  reader,
  scroll,
  settle,
  stubPage,
  SYNC,
  text,
} from "./paper-dom";

beforeEach(stubPage);

afterEach(unmountAll);

describe("choosing a passage", () => {
  it("selects a clicked passage and shows Pick on it alone, ready on a quotable passage", async () => {
    await reader();
    expect(pickButtons()).toHaveLength(0);
    articles()[1]?.click();
    await settle();
    await vi.dynamicImportSettled();
    await settle();
    expect(articles()[1]?.getAttribute("aria-current")).toBe("true");
    expect(articles()[0]?.hasAttribute("aria-current")).toBe(false);
    expect(pickButtons()).toHaveLength(1);
    const pick = pickButtons()[0] as HTMLButtonElement;
    expect(articles()[1]?.contains(pick)).toBe(true);
    expect(pick.getAttribute("aria-disabled")).toBeNull();
    expect(pick.getAttribute("aria-haspopup")).toBe("dialog");
    expect(usePaperStore().selected[OVERVIEW]).toBe(1);
  });

  it("keeps the selected passage when a click ends a text selection", async () => {
    await reader();
    vi.spyOn(window, "getSelection").mockReturnValue({ isCollapsed: false } as Selection);
    articles()[2]?.click();
    expect(usePaperStore().selected[OVERVIEW]).toBeUndefined();
  });

  it("is one tab stop, moved by the arrows, Home and End, and selects with Enter", async () => {
    await reader();
    const tabStops = () => articles().filter((a) => a.tabIndex === 0);
    expect(tabStops()).toEqual([articles()[0]]);
    (articles()[0] as HTMLElement).focus();
    for (const [pressed, landed] of [["ArrowDown", 1], ["End", 2], ["ArrowDown", 2], ["Home", 0], ["ArrowUp", 0]] as const) {
      expect(key(document.activeElement as Element, { key: pressed }).defaultPrevented).toBe(true);
      await settle();
      expect(document.activeElement).toBe(articles()[landed]);
      expect(tabStops()).toEqual([articles()[landed]]);
    }
    key(articles()[0] as Element, { key: "ArrowDown" });
    await settle();
    key(document.activeElement as Element, { key: "Enter" });
    await settle();
    expect(usePaperStore().selected[OVERVIEW]).toBe(1);
  });

  it("leaves other keys, modified keys and keys on a passage's buttons alone", async () => {
    await reader();
    const first = articles()[0] as HTMLElement;
    first.focus();
    expect(key(first, { key: "x" }).defaultPrevented).toBe(false);
    expect(key(first, { key: "ArrowDown", ctrlKey: true }).defaultPrevented).toBe(false);
    first.click();
    await settle();
    await vi.dynamicImportSettled();
    await settle();
    expect(key(pickButtons()[0] as Element, { key: "Enter" }).defaultPrevented).toBe(false);
    expect(document.activeElement).toBe(articles()[0]);
  });

  it("focuses or scrolls to a passage when its host asks", async () => {
    const { exposed } = await reader();
    await exposed.value?.focusPassage(2);
    await settle();
    expect(document.activeElement).toBe(articles()[2]);
    scroll.to.mockClear();
    exposed.value?.scrollToPassage(0);
    expect(scroll.to).toHaveBeenCalled();
  });

  it("does nothing for a host that asks before a paper is shown", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    const { exposed } = await reader();
    expect(await exposed.value?.focusPassage(0)).toBeUndefined();
    expect(exposed.value?.scrollToPassage(0)).toBeUndefined();
  });

  it("keeps one mount when its key changes, and returns to where a paper was read", async () => {
    const { key: citekey } = await reader();
    const root = document.querySelector("h3")?.parentElement?.parentElement?.parentElement;
    const scroller = document.querySelector('[role="feed"]')?.parentElement as HTMLElement;
    scroller.scrollTop = 300;
    scroller.dispatchEvent(new Event("scroll"));
    expect(usePaperStore().scrollTop[OVERVIEW]).toBe(300);
    citekey.value = FACTORY;
    await settle();
    expect(document.querySelector("h3")?.parentElement?.parentElement?.parentElement).toBe(root);
    expect(text()).toContain(`${FACTORY} · pages`);
    citekey.value = OVERVIEW;
    await settle();
    expect((document.querySelector('[role="feed"]')?.parentElement as HTMLElement).scrollTop).toBe(300);
  });
});

async function hiding(min: number, citekey = OVERVIEW) {
  const mounted = await reader(citekey);
  useConnectionStore().minPassageChars = min;
  await settle();
  return mounted;
}

function indexes(): string[] {
  return articles().map((article) => article.dataset.index ?? "");
}

function button(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent?.trim() === name);
}

describe("short passages", () => {
  it("hides nothing until the status has said how short is short", async () => {
    await reader();
    expect(indexes()).toEqual(["0", "1", "2"]);
    expect(text()).not.toContain("short passage");
  });

  it("hides passages under the minimum but never a heading, says how many, and shows and hides them on request", async () => {
    await hiding(60);
    expect(indexes()).toEqual(["0"]);
    expect(text()).toContain("2 short passages hidden");
    expect(text()).toContain(`${OVERVIEW} · docling · 3 passages`);
    expect(button("Show")?.getAttribute("aria-label")).toBe("Show short passages");
    button("Show")?.click();
    await settle();
    expect(indexes()).toEqual(["0", "1", "2"]);
    expect(text()).toContain("2 short passages shown");
    button("Hide")?.click();
    await settle();
    expect(indexes()).toEqual(["0"]);
  });

  it("names each shown passage by its place in the paper", async () => {
    await hiding(42);
    expect(articles().map((article) => article.getAttribute("aria-label"))).toEqual([
      "Passage 1 of 3, page 1",
      "Passage 3 of 3, page 2",
    ]);
    expect(text()).toContain("1 short passage hidden");
  });

  it.each([
    [0, OVERVIEW],
    [60, FACTORY],
  ])("hides nothing with a minimum of %i in %s", async (min, citekey) => {
    await hiding(min, citekey);
    expect(indexes()).toEqual(["0", "1", "2"]);
    expect(text()).not.toContain("short passage");
  });

  it("steps the arrows over hidden passages and selects the one landed on", async () => {
    await hiding(42);
    (articles()[0] as HTMLElement).focus();
    key(articles()[0] as Element, { key: "ArrowDown" });
    await settle();
    expect(document.activeElement?.getAttribute("data-index")).toBe("2");
    key(document.activeElement as Element, { key: "Enter" });
    await settle();
    expect(usePaperStore().selected[OVERVIEW]).toBe(2);
    key(document.activeElement as Element, { key: "Home" });
    await settle();
    expect(document.activeElement?.getAttribute("data-index")).toBe("0");
  });

  it("keeps a selected short passage shown once the rest are hidden again", async () => {
    await hiding(60);
    button("Show")?.click();
    await settle();
    articles()[1]?.click();
    await settle();
    button("Hide")?.click();
    await settle();
    expect(indexes()).toEqual(["0", "1"]);
    expect(articles()[1]?.getAttribute("aria-current")).toBe("true");
    expect(text()).toContain("1 short passage hidden");
  });

  it("shows a hidden passage its host asks to focus, and keeps the tab stop on a shown one", async () => {
    const { exposed } = await hiding(60);
    usePaperStore().reveal(OVERVIEW, 2);
    usePaperStore().reveal(OVERVIEW, 2);
    await exposed.value?.focusPassage(2);
    await settle();
    expect(document.activeElement?.getAttribute("data-index")).toBe("2");
    expect(usePaperStore().revealed[OVERVIEW]).toEqual([2]);
    usePaperStore().revealed[OVERVIEW] = [];
    await settle();
    expect(articles().filter((article) => article.tabIndex === 0).map((article) => article.dataset.index)).toEqual(["0"]);
  });

  it("returns to where a paper was read with short passages hidden", async () => {
    const { key: citekey } = await hiding(60);
    const scroller = document.querySelector('[role="feed"]')?.parentElement as HTMLElement;
    scroller.scrollTop = 120;
    scroller.dispatchEvent(new Event("scroll"));
    citekey.value = FACTORY;
    await settle();
    citekey.value = OVERVIEW;
    await settle();
    expect((document.querySelector('[role="feed"]')?.parentElement as HTMLElement).scrollTop).toBe(120);
    expect(indexes()).toEqual(["0"]);
  });

  it("shows an empty feed and the count when every passage is short", async () => {
    const only = { ...PAPERS[OVERVIEW]!, passages: PAPERS[OVERVIEW]!.passages.slice(1) };
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(only) })));
    await hiding(60);
    expect(articles()).toHaveLength(0);
    expect(text()).toContain("2 short passages hidden");
  });
});

describe("the page names no issue or pull request", () => {
  it.each([OVERVIEW, FACTORY, INTEROP, SYNC])("in any text, name or tooltip of %s", async (citekey) => {
    await reader(citekey);
    articles()[0]?.click();
    await settle();
    pickButtons()[0]?.focus();
    await settle();
    const named = [...document.querySelectorAll("[aria-label]")].map((e) => e.getAttribute("aria-label")).join(" ");
    for (const found of [text(), named]) {
      expect(found).not.toMatch(/#\d|\bissue\b|\bPR\b|pull request/i);
    }
  });
});

describe("the Outline step's Paper pane", () => {
  it("hands any text in ?paper= to the core, which refuses what is not a citekey", async () => {
    await mountWithApp(OutlineBody, {}, `${OUTLINE}&paper=a/b`);
    await vi.dynamicImportSettled();
    await settle();
    expect(fetch).toHaveBeenCalledWith("/api/paper?citekey=a%2Fb", expect.anything());
    expect(text()).toContain("a/b is not in the corpus");
  });

  it("asks for a paper when none is open", async () => {
    await mountWithApp(OutlineBody);
    expect(text()).toContain("Choose a paper in the Corpus list.");
  });

  it("opens the paper its route names, in the same shell as the root", async () => {
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
    const { router } = await mountWithApp(AppShell);
    const shell = document.querySelector("body [data-tier]");
    await router.push(`${OUTLINE}&paper=${OVERVIEW}`);
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector("body [data-tier]")).toBe(shell);
    expect(document.querySelector('[data-pane="paper"]')?.textContent).toContain(`${OVERVIEW} · docling · 3 passages`);
  });
});
