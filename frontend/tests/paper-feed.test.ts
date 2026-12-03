import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import PaperPane from "@/panes/PaperPane.vue";
import AppShell from "@/shell/AppShell.vue";
import { usePaperStore } from "@/stores/paper";

import { mountWithApp, unmountAll } from "./helpers";
import {
  articles,
  FACTORY,
  INTEROP,
  key,
  OVERVIEW,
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
  it("selects a clicked passage and shows Pick on it alone, disabled, with its tooltip", async () => {
    await reader();
    expect(pickButtons()).toHaveLength(0);
    articles()[1]?.click();
    await settle();
    expect(articles()[1]?.getAttribute("aria-current")).toBe("true");
    expect(articles()[0]?.hasAttribute("aria-current")).toBe(false);
    expect(pickButtons()).toHaveLength(1);
    const pick = pickButtons()[0] as HTMLButtonElement;
    expect(articles()[1]?.contains(pick)).toBe(true);
    expect(pick.getAttribute("aria-disabled")).toBe("true");
    pick.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Not yet available in the webapp");
    pick.click();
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

describe("the Paper pane", () => {
  it("hands any text after /paper/ to the core, which refuses what is not a citekey", async () => {
    const { router } = await mountWithApp(PaperPane);
    await router.push("/workspace/a/b");
    await settle();
    expect(fetch).toHaveBeenCalledWith("/api/paper?citekey=a%2Fb", expect.anything());
    expect(text()).toContain("a/b is not in the corpus");
  });

  it("says no paper is open at the workspace's root", async () => {
    await mountWithApp(PaperPane);
    expect(text()).toContain("No paper is open.");
  });

  it("opens the paper its route names, in the same shell as the root", async () => {
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9" });
    const { router } = await mountWithApp(AppShell);
    const shell = document.querySelector("body [data-tier]");
    await router.push(`/workspace/${OVERVIEW}?pane=paper`);
    await settle();
    expect(document.querySelector("body [data-tier]")).toBe(shell);
    expect(document.querySelector('[data-pane="paper"]')?.textContent).toContain(`${OVERVIEW} · docling · 3 passages`);
  });
});
