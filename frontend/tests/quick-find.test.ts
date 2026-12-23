import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { escapeStep } from "@/keys/escape";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { useQuickStore } from "@/stores/quick";

import { ABSENT } from "./corpus-data";
import type { LedgerFound } from "@/api/generated/corpus/ledger";

import { asked, explorerServer, found } from "./explorer-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { key, settle } from "./paper-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

function box(): HTMLInputElement {
  return document.querySelector("[data-search-box]") as HTMLInputElement;
}

async function rested() {
  await vi.advanceTimersByTimeAsync(DELAY);
  await vi.dynamicImportSettled();
  await settle();
}

async function typed(text: string, width = 1440, shown?: LedgerFound) {
  const fetcher = explorerServer({ found: shown });
  const mounted = await mountWithApp(AppShell, {}, "/");
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await settle();
  if (width < 900) {
    (document.querySelector('header [aria-label="Search"]') as HTMLButtonElement).click();
    await settle();
  }
  box().focus();
  box().value = text;
  box().dispatchEvent(new Event("input", { bubbles: true }));
  await rested();
  return { ...mounted, fetcher };
}

function groups(): string[][] {
  return [...document.querySelectorAll("#quick-find [role='group']")].map((group) => [...group.children].map((part) => part.textContent?.trim() as string));
}

describe("quick-find on the top-bar box", () => {
  it("asks for the groups on its own lane and shows them under their counts", async () => {
    const { fetcher } = await typed("factory");
    expect(asked(fetcher, "/api/corpus/ledger?find")).toEqual(["/api/corpus/ledger?find=factory&grouped=true&limit=5"]);
    expect(groups()).toEqual([
      ["Citekeys 1", "sample_dt_factory_2022"],
      ["Authors 1", "C. Chen (1)"],
      ["Titles 11", "State Synchronisation Strategies for Operational Digital Twins"],
    ]);
    expect(box().getAttribute("role")).toBe("combobox");
    expect(box().getAttribute("aria-expanded")).toBe("true");
  });

  it("moves into the list with the arrows and opens a citekey's paper on Enter", async () => {
    const { router } = await typed("factory");
    expect(key(box(), { key: "ArrowDown" }).defaultPrevented).toBe(true);
    await settle();
    expect(box().getAttribute("aria-activedescendant")).toBe("quick-option-0");
    expect(document.getElementById("quick-option-0")?.getAttribute("aria-selected")).toBe("true");
    key(box(), { key: "Enter" });
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/paper/sample_dt_factory_2022");
    expect(useQuickStore().open).toBe(false);
  });

  it("lists an author's papers when the author is chosen", async () => {
    const { router } = await typed("chen");
    key(box(), { key: "ArrowDown" });
    key(box(), { key: "ArrowDown" });
    await settle();
    key(box(), { key: "Enter" });
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/search?author=C.+Chen");
  });

  it("chooses a title with the pointer", async () => {
    const { router } = await typed("twin");
    document.getElementById("quick-option-2")!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/paper/sample_dt_sync_2023");
  });

  it("asks for nothing but the ledger's groups while typing", async () => {
    const { fetcher } = await typed("factory");
    expect(asked(fetcher, "/api/draft/retrieve/search")).toEqual([]);
  });

  it("ends with Show all in Find, which lists every match", async () => {
    const { router } = await typed("factory ");
    const all = document.getElementById("quick-option-3")!;
    expect(all.textContent?.trim()).toBe("Show all in Find");
    all.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/search?q=factory");
  });

  it("shows all in Find on Enter while no option is active, and does nothing for an empty box", async () => {
    const { router } = await typed("factory");
    expect(key(box(), { key: "ArrowUp", ctrlKey: true }).defaultPrevented).toBe(false);
    expect(key(box(), { key: "Tab" }).defaultPrevented).toBe(false);
    expect(key(box(), { key: "Enter", isComposing: true }).defaultPrevented).toBe(false);
    key(box(), { key: "Enter" });
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/search?q=factory");
    useQuickStore().clear();
    expect(key(box(), { key: "Enter" }).defaultPrevented).toBe(false);
  });

  it("offers nothing without a ledger", async () => {
    await typed("factory", 1440, ABSENT as unknown as LedgerFound);
    expect(document.querySelector("#quick-find")).toBeNull();
    expect(key(box(), { key: "ArrowDown" }).defaultPrevented).toBe(false);
  });

  it("offers nothing when the ledger has no match", async () => {
    const none = found("zebra", { citekeys: [], authors: [], titles: [], counts: { citekeys: 0, authors: 0, titles: 0 } });
    await typed("zebra", 1440, none);
    expect(document.querySelector("#quick-find")).toBeNull();
  });

  it("closes the popup on the first Esc and clears the search on the second", async () => {
    await typed("factory");
    expect(key(box(), { key: "Escape" }).defaultPrevented).toBe(true);
    await settle();
    expect(document.querySelector("#quick-find")).toBeNull();
    expect(useQuickStore().text).toBe("factory");
    key(box(), { key: "Escape" });
    await settle();
    expect(useQuickStore().text).toBe("");
  });

  it("closes the popup when focus leaves the box", async () => {
    await typed("factory");
    box().dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: document.body }));
    await settle();
    expect(document.querySelector("#quick-find")).toBeNull();
  });

  it("keeps the popup shut when its answer arrives after focus has left the box", async () => {
    explorerServer();
    await mountWithApp(AppShell, {}, "/");
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
    await settle();
    box().focus();
    box().value = "factory";
    box().dispatchEvent(new Event("input", { bubbles: true }));
    const prompt = document.querySelector("#agent-prompt") as HTMLElement;
    prompt.focus();
    await rested();
    expect(useQuickStore().open).toBe(false);
    expect(document.querySelector("#quick-find")).toBeNull();
    expect(escapeStep({ dialog: false, popup: useQuickStore().open, reader: false, inSearch: false, inTextBox: true, searching: true })).toBe("leave");
    box().focus();
    key(box(), { key: "ArrowDown" });
    await settle();
    expect(document.querySelector("#quick-find")).not.toBeNull();
  });

  it("clears the groups with the box below 900px", async () => {
    await typed("factory", 375);
    expect(groups()).toHaveLength(3);
    (document.querySelector('[aria-label="Close search"]') as HTMLButtonElement).click();
    await settle();
    expect(useQuickStore().text).toBe("");
  });

  it("puts the popup's step after a dialog's and before the search's", () => {
    const state = { dialog: false, popup: true, inSearch: true, inTextBox: true, searching: true };
    expect(escapeStep(state)).toBe("popup");
    expect(escapeStep({ ...state, dialog: true })).toBe("dialog");
    expect(escapeStep({ ...state, popup: false })).toBe("clear");
  });
});
