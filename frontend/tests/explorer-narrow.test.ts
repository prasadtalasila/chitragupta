import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { useShellStore } from "@/stores/shell";

import { explorerServer } from "./explorer-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { key, settle } from "./paper-dom";

const SYNC = "sample_dt_sync_2023";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1200, height: 600, top: 0, bottom: 600 } as DOMRect);
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get: () => 600 });
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

async function rested(ms = DELAY) {
  await vi.advanceTimersByTimeAsync(ms);
  await vi.dynamicImportSettled();
  await settle();
}

async function explorerAt(width = 1440, at = "/corpus", plan: Parameters<typeof explorerServer>[0] = {}) {
  const fetcher = explorerServer(plan);
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await rested();
  return { ...mounted, fetcher };
}

function grid(): HTMLElement {
  return document.querySelector("[data-results-grid]") as HTMLElement;
}

describe("the explorer at 1024px", () => {
  it("puts the table and the details in tabs, shows the details on a click or Enter, and opens the paper from them", async () => {
    const { router } = await explorerAt(1024);
    expect([...document.querySelectorAll('[role="tablist"][aria-label="Table | Details"] [role="tab"]')].map((found) => found.textContent)).toEqual(["Table", "Details"]);
    const second = document.querySelector("[data-split-second]") as HTMLElement;
    expect(second.style.display).toBe("none");
    (document.querySelector(`[data-citekey="${SYNC}"]`) as HTMLElement).click();
    await settle();
    expect(second.style.display).toBe("");
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    (document.querySelector('[role="tablist"][aria-label="Table | Details"] [role="tab"]') as HTMLElement).dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(second.style.display).toBe("none");
    grid().focus();
    key(grid(), { key: "Enter" });
    await settle();
    expect(second.style.display).toBe("");
    expect(router.currentRoute.value.path).toBe("/corpus/search");
    [...second.querySelectorAll("button")].find((found) => found.textContent?.trim() === "Open paper")!.click();
    await rested();
    expect(router.currentRoute.value.path).toBe(`/paper/${SYNC}`);
  });
});

describe("the explorer below 900px", () => {
  it("lists cards, opens the details full screen by a push, and goes back from them", async () => {
    const { router } = await explorerAt(375);
    expect([...document.querySelectorAll('[aria-label="Papers"] button[data-citekey]')]).toHaveLength(5);
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("5 · sorted by citekey");
    (document.querySelector(`[aria-label="Papers"] button[data-citekey="${SYNC}"]`) as HTMLButtonElement).click();
    await rested();
    expect(router.currentRoute.value.query).toMatchObject({ sel: SYNC, view: "detail" });
    expect(document.querySelector("[data-detail-title]")?.textContent).toContain("Synchronisation");
    const back = vi.spyOn(router, "back");
    (document.querySelector('[aria-label="Back to the results"]') as HTMLButtonElement).click();
    expect(back).toHaveBeenCalled();
  });

  it.each([
    [{ fail: "never" }, "Finding papers…"],
    [{ fail: 500 }, "The list could not load (500: boom)."],
    [{ fail: "offline" }, "The corpus cannot load while the server is not answering."],
    [{ rows: [] }, "No paper matches."],
  ] as const)("says %j as %s", async (plan, said) => {
    await explorerAt(375, "/corpus", plan as never);
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain(said);
  });
});
