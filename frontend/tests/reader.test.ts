import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { escapeStep } from "@/keys/escape";
import { REST } from "@/explorer/lines";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { useExplorerStore } from "@/stores/explorer";
import { useSearchStore } from "@/stores/search";
import { useShellStore } from "@/stores/shell";

import { explorerServer } from "./explorer-data";
import { mountWithApp, OUTLINE, stubResizeObserver, unmountAll } from "./helpers";
import { key, settle } from "./paper-dom";

const OVERVIEW = "sample_dt_overview_2024";
const SYNC = "sample_dt_sync_2023";
const FACTORY = "sample_dt_factory_2022";
const INTEROP = "sample_std_interop_2021";

let observer: ReturnType<typeof stubResizeObserver>;
let height = 600;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  height = 600;
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get: () => height });
  HTMLElement.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

async function rested(ms = DELAY) {
  await vi.advanceTimersByTimeAsync(ms);
  await vi.dynamicImportSettled();
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
}

async function at(path: string, width = 1440) {
  explorerServer();
  const mounted = await mountWithApp(AppShell, {}, path);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await rested();
  return mounted;
}

function list(): HTMLElement {
  return document.querySelector("[data-reader-list]") as HTMLElement;
}

function button(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name || found.getAttribute("aria-label") === name) as HTMLButtonElement;
}

describe("R1's list", () => {
  it("selects at once and opens after the rest, by replace", async () => {
    const { router } = await at(`/paper/${OVERVIEW}`);
    const replace = vi.spyOn(router, "replace");
    expect(list().getAttribute("aria-activedescendant")).toBe("reader-row-0");
    list().focus();
    key(list(), { key: "ArrowDown" });
    key(list(), { key: "ArrowDown" });
    await settle();
    expect(list().getAttribute("aria-activedescendant")).toBe("reader-row-2");
    expect(replace).not.toHaveBeenCalled();
    await rested(REST);
    expect(router.currentRoute.value.fullPath).toBe(`/paper/${FACTORY}?sel=${FACTORY}`);
    expect(replace).toHaveBeenCalledTimes(1);
  });

  it("opens at once on Enter or a click, and leaves other keys alone", async () => {
    const { router } = await at(`/paper/${FACTORY}`);
    key(list(), { key: "End" });
    expect(key(list(), { key: "Enter" }).defaultPrevented).toBe(true);
    await rested(0);
    expect(router.currentRoute.value.params.citekey).toBe(INTEROP);
    (document.querySelector(`[data-reader-list] [data-citekey="${SYNC}"]`) as HTMLElement).click();
    await rested(0);
    expect(router.currentRoute.value.params.citekey).toBe(SYNC);
    expect(key(list(), { key: "j" }).defaultPrevented).toBe(false);
    expect(key(list(), { key: "ArrowDown", altKey: true }).defaultPrevented).toBe(false);
  });

  it("stays in R1 when its search changes, the open paper still open", async () => {
    const { router } = await at(`/paper/${SYNC}?q=twin&sel=${SYNC}`);
    const box = document.querySelector('input[aria-label="Search the results"]') as HTMLInputElement;
    box.value = "state";
    box.dispatchEvent(new Event("input"));
    await rested();
    expect(router.currentRoute.value.fullPath).toBe(`/paper/${SYNC}?q=state&sel=${SYNC}`);
    box.value = "";
    box.dispatchEvent(new Event("input"));
    await rested();
    expect(router.currentRoute.value.fullPath).toBe(`/paper/${SYNC}?sel=${SYNC}`);
    expect(useExplorerStore().query.q).toBe("");
  });
});

describe("Prev and Next at 1024px", () => {
  it("open the neighbours by replace, and stop at either end", async () => {
    const { router } = await at(`/paper/${OVERVIEW}`, 1024);
    button("Previous paper").click();
    await rested(0);
    expect(router.currentRoute.value.params.citekey).toBe(OVERVIEW);
    button("Next paper").click();
    await rested(0);
    expect(router.currentRoute.value.fullPath).toBe(`/paper/${SYNC}?sel=${SYNC}`);
    button("Results 5").click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
  });
});

describe("the ways back", () => {
  it("goes back when the search's list was the entry before, and selects the paper open last", async () => {
    const { router } = await at(`/corpus?q=twin&sel=${FACTORY}`);
    await router.push(`/paper/${FACTORY}?q=twin&sel=${FACTORY}`);
    await rested();
    await router.replace(`/paper/${SYNC}?q=twin&sel=${SYNC}`);
    await rested();
    const back = vi.spyOn(router, "back");
    button("Results").click();
    await rested();
    expect(back).toHaveBeenCalled();
    await router.push(`/corpus?q=twin&sel=${FACTORY}`);
    await router.push(`/paper/${SYNC}?q=twin&sel=${SYNC}`);
    await router.push(`/corpus?q=twin&sel=${FACTORY}`);
    await rested();
    expect(router.currentRoute.value.fullPath).toBe(`/corpus/search?q=twin&sel=${SYNC}`);
    expect(document.activeElement).toBe(document.querySelector("[data-results-grid]"));
  });

  it("pushes the search URL when R1 was reached another way", async () => {
    const { router } = await at(`/paper/${SYNC}?q=twin&sel=${SYNC}`);
    button("Table: back to the results").click();
    await rested();
    expect(router.currentRoute.value.fullPath).toBe(`/corpus/search?q=twin&sel=${SYNC}`);
    await router.push(`/paper/${OVERVIEW}?q=state`);
    await rested();
    await router.push(`/corpus?q=twin&sel=${FACTORY}`);
    await rested();
    expect(router.currentRoute.value.fullPath).toBe(`/corpus/search?q=twin&sel=${FACTORY}`);
  });

  it("goes back on Esc from the reader or the page, after a text box's own step", async () => {
    const { router } = await at(`/paper/${SYNC}?q=twin&sel=${SYNC}`);
    const box = document.querySelector('input[aria-label="Search the results"]') as HTMLInputElement;
    box.focus();
    expect(key(box, { key: "Escape" }).defaultPrevented).toBe(true);
    await rested();
    expect(router.currentRoute.value.name).toBe("paper");
    expect(document.activeElement).toBe(document.querySelector('[data-pane="list"]'));
    key(document.activeElement!, { key: "Escape" });
    await rested();
    expect(router.currentRoute.value.fullPath).toBe(`/corpus/search?q=twin&sel=${SYNC}`);
  });

  it("clears an active search before leaving, and leaves nothing elsewhere", async () => {
    const { router } = await at(`/paper/${SYNC}`);
    useSearchStore().query = "twin";
    (document.activeElement as HTMLElement | null)?.blur();
    key(document.body, { key: "Escape" });
    await rested();
    expect(router.currentRoute.value.name).toBe("paper");
    expect(useSearchStore().query).toBe("");
    await router.push("/corpus");
    await rested();
    expect(key(document.body, { key: "Escape" }).defaultPrevented).toBe(false);
  });

  it("puts R1's step last in the Esc chain", () => {
    const none = { dialog: false, popup: false, inSearch: false, inTextBox: false, searching: false };
    expect(escapeStep({ ...none, reader: true })).toBe("back");
    expect(escapeStep({ ...none, reader: true, searching: true })).toBe("clear");
    expect(escapeStep(none)).toBe("none");
  });
});

describe("restoring the explorer", () => {
  beforeEach(() => {
    Object.defineProperty(HTMLElement.prototype, "scrollTop", {
      configurable: true,
      get() {
        return (this as { kept?: number }).kept ?? 0;
      },
      set(top: number) {
        (this as { kept?: number }).kept = top;
      },
    });
  });

  async function restored(path: string, saved: number | null, rows: number) {
    const mounted = await at("/corpus");
    await mounted.router.push(OUTLINE);
    await rested();
    if (saved !== null) useExplorerStore().scrollTop[useExplorerStore().key] = saved;
    height = rows;
    await mounted.router.push(path);
    await rested();
    return (document.querySelector("[data-results-scroller]") as HTMLElement).scrollTop;
  }

  it("keeps a saved offset that shows the selection", async () => {
    expect(await restored(`/corpus?sel=${SYNC}`, 0, 600)).toBe(0);
  });

  it("brings a selection above the saved offset into view", async () => {
    expect(await restored(`/corpus?sel=${OVERVIEW}`, 100, 600)).toBe(0);
  });

  it("brings a selection below the view into view, with no offset saved", async () => {
    expect(await restored(`/corpus?sel=${INTEROP}`, null, 40)).toBe(4 * 36 + 36 - 40);
  });

  it("keeps no scroll made before the restore", async () => {
    const { router } = await at("/corpus");
    await router.push(OUTLINE);
    await rested();
    const restore = vi.spyOn(window, "requestAnimationFrame").mockImplementation(() => 0);
    await router.push(`/corpus?sel=${SYNC}`);
    await vi.advanceTimersByTimeAsync(0);
    await vi.dynamicImportSettled();
    await settle();
    expect(restore).toHaveBeenCalled();
    const scroller = document.querySelector("[data-results-scroller]") as HTMLElement;
    scroller.scrollTop = 50;
    scroller.dispatchEvent(new Event("scroll"));
    expect(useExplorerStore().scrollTop[useExplorerStore().key]).toBeUndefined();
  });
});
