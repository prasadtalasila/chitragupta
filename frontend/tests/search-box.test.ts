import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { DELAY } from "@/search/schedule";
import TopBar from "@/shell/TopBar.vue";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useQuickStore } from "@/stores/quick";
import { useShellStore } from "@/stores/shell";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { key, settle, stubPage } from "./paper-dom";
import { queryServer, savedList, savedRow, sent } from "./query-data";

const ROW = savedRow("20261223-stale-state-0a1b2c", { query: "Stale state", saved_at: "2026-12-23T10:00:00+01:00" });

function box(): HTMLInputElement | null {
  return document.querySelector("[data-search-box]");
}

function button(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll("button")].find((b) => b.getAttribute("aria-label") === name);
}

function radio(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>('header [role="radio"]')].find((found) => found.textContent?.trim() === name)!;
}

function options(): string[] {
  return [...document.querySelectorAll('#quick-find [role="option"]')].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
}

async function bar(width = 1440, list: () => unknown = () => answer(savedList([ROW]))) {
  const fetcher = queryServer({ list });
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  const mounted = await mountWithApp(TopBar);
  useLayoutStore().setWidth(width);
  await settle();
  return { ...mounted, fetcher };
}

async function typeInto(text: string): Promise<void> {
  const input = box() as HTMLInputElement;
  input.focus();
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await settle();
}

async function rested(): Promise<void> {
  await vi.advanceTimersByTimeAsync(DELAY);
  await vi.dynamicImportSettled();
  await settle();
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  stubPage();
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

describe("the search box", () => {
  it("sits in a search landmark after the project, with its shortcut and no corpus button", async () => {
    await bar();
    const landmark = document.querySelector('[role="search"]') as HTMLElement;
    expect(landmark.contains(box())).toBe(true);
    expect([box()?.type, box()?.getAttribute("aria-label"), box()?.placeholder]).toEqual(["search", "Find a paper, from anywhere", "Find a paper"]);
    expect(box()?.getAttribute("aria-keyshortcuts")).toBe("Control+K");
    expect(landmark.querySelector("kbd")?.textContent).toBe("Ctrl K");
    expect(landmark.querySelector("a")).toBeNull();
    const header = (document.querySelector("header") as HTMLElement).textContent as string;
    await typeInto("x");
    expect(landmark.querySelector("kbd")).toBeNull();
    expect(header.indexOf("chitragupta")).toBeLessThan(header.indexOf("Ctrl K"));
  });

  it("shows Cmd's sign on macOS", async () => {
    vi.spyOn(navigator, "platform", "get").mockReturnValue("MacIntel");
    await bar();
    expect(box()?.getAttribute("aria-keyshortcuts")).toBe("Meta+K");
    expect(document.querySelector('[role="search"] kbd')?.textContent).toBe("⌘ K");
  });

  it.each([
    [1399, null, true],
    [1400, "Ctrl K", false],
  ])("at %ipx shows the shortcut as %s, and keeps the offline words for screen readers only: %s", async (width, hint, hidden) => {
    await bar(width);
    expect(document.querySelector('[role="search"] kbd')?.textContent ?? null).toBe(hint);
    useConnectionStore().link = "offline";
    await settle();
    expect(document.getElementById("search-offline")?.classList.contains("sr-only")).toBe(hidden);
  });

  it("says search needs the server while the connection is down", async () => {
    await bar();
    useConnectionStore().link = "offline";
    await settle();
    expect(document.getElementById(box()?.getAttribute("aria-describedby") as string)?.textContent).toBe("Search needs the server");
    useConnectionStore().link = "connected";
    await settle();
    expect(box()?.hasAttribute("aria-describedby")).toBe(false);
  });
});

describe("the Find | Query switch", () => {
  it("is a radio group with Find chosen, moved by click and by the arrows", async () => {
    await bar();
    const group = document.querySelector('header [role="radiogroup"]')!;
    expect(group.getAttribute("aria-label")).toBe("What the box does");
    expect([radio("Find").getAttribute("aria-checked"), radio("Query").getAttribute("aria-checked")]).toEqual(["true", "false"]);
    expect([radio("Find").tabIndex, radio("Query").tabIndex]).toEqual([0, -1]);
    radio("Query").click();
    await settle();
    expect([box()?.placeholder, box()?.getAttribute("aria-label"), document.activeElement]).toEqual(["Query your papers", "Query your papers, from anywhere", box()]);
    radio("Query").focus();
    expect(key(radio("Query"), { key: "ArrowRight" }).defaultPrevented).toBe(true);
    await settle();
    expect([radio("Find").getAttribute("aria-checked"), document.activeElement]).toEqual(["true", radio("Find")]);
    expect(key(radio("Find"), { key: "a" }).defaultPrevented).toBe(false);
  });

  it("offers the query itself first, then the saved queries that hold the text", async () => {
    const { fetcher } = await bar();
    radio("Query").click();
    await typeInto(" stale ");
    expect(options()).toEqual(["Query the papers for stale Enter ↵"]);
    await rested();
    expect(sent(fetcher, "list")).toEqual(["/api/draft/query/list?find=stale"]);
    expect(options()).toEqual(["Query the papers for stale Enter ↵", "Stale state 23 Dec 2026"]);
    expect(document.querySelector("#quick-find")?.textContent).toContain("Saved queries");
    expect(document.querySelector('#quick-find [aria-selected="true"]')?.id).toBe("quick-option-0");
  });

  it("opens the Query page on Enter, then empties the box and goes back to Find", async () => {
    const { router } = await bar();
    radio("Query").click();
    await typeInto("stale  twin");
    key(box()!, { key: "Enter" });
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/query?q=stale+twin");
    expect([useQuickStore().text, radio("Find").getAttribute("aria-checked")]).toEqual(["", "true"]);
  });

  it("opens a saved query chosen from the list", async () => {
    const { router } = await bar();
    radio("Query").click();
    await typeInto("stale");
    await rested();
    key(box()!, { key: "ArrowDown" });
    await settle();
    key(box()!, { key: "Enter" });
    await rested();
    expect(router.currentRoute.value.query).toEqual({ saved: ROW.id });
    expect(radio("Find").getAttribute("aria-checked")).toBe("true");
  });

  it.each([
    ["quick-option-0", "/corpus/query?q=stale"],
    ["quick-option-1", `/corpus/query?saved=${ROW.id}`],
  ])("takes %s with the pointer", async (option, path) => {
    const { router } = await bar();
    radio("Query").click();
    await typeInto("stale");
    await rested();
    document.getElementById(option)!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    await rested();
    expect(router.currentRoute.value.fullPath).toBe(path);
  });

  it("still queries on Enter once the list was closed", async () => {
    const { router } = await bar();
    radio("Find").focus();
    key(radio("Find"), { key: "ArrowLeft" });
    await settle();
    await typeInto("stale");
    useQuickStore().close();
    await settle();
    expect(options()).toEqual([]);
    key(box()!, { key: "Enter" });
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/query?q=stale");
  });

  it("still offers the query when the saved ones cannot be read", async () => {
    await bar(1440, () => answer({ detail: "boom" }, 500));
    radio("Query").click();
    await typeInto("stale");
    await rested();
    expect(options()).toEqual(["Query the papers for stale Enter ↵"]);
  });

  it("asks again for the text it holds when it is switched", async () => {
    const { fetcher } = await bar();
    await typeInto("stale");
    radio("Query").click();
    await rested();
    expect(sent(fetcher, "list")).toHaveLength(1);
    expect(options()[0]).toBe("Query the papers for stale Enter ↵");
    radio("Find").click();
    await settle();
    expect(options()).toEqual([]);
  });
});

describe("the search box on a narrow screen", () => {
  it("is a button that expands the box over the top bar and focuses it, the switch in words", async () => {
    await bar(375);
    expect(box()).toBeNull();
    button("Search")?.click();
    await settle();
    expect(useShellStore().searchOpen).toBe(true);
    expect(document.activeElement).toBe(box());
    expect(document.querySelector('[role="search"] kbd')).toBeNull();
    expect([radio("Find").textContent?.trim(), radio("Query").textContent?.trim()]).toEqual(["Find", "Query"]);
  });

  it("folds away when focus leaves it empty, and stays while it holds text", async () => {
    await bar(375);
    button("Search")?.click();
    await settle();
    await typeInto("synchronisation");
    box()!.dispatchEvent(new FocusEvent("focusout", { bubbles: true }));
    await settle();
    expect(box()).not.toBeNull();
    await typeInto("");
    box()!.dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: button("Close search") }));
    await settle();
    expect(box()).not.toBeNull();
    box()!.dispatchEvent(new FocusEvent("focusout", { bubbles: true }));
    await settle();
    expect(box()).toBeNull();
  });

  it("closes with its button, emptying the box", async () => {
    await bar(375);
    button("Search")?.click();
    await settle();
    await typeInto("synchronisation");
    button("Close search")?.click();
    await settle();
    expect([useQuickStore().text, useShellStore().searchOpen, box()]).toEqual(["", false, null]);
  });
});
