import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useExplorerStore } from "@/stores/explorer";
import { useShellStore } from "@/stores/shell";

import { ROWS } from "./corpus-data";
import type { explorerServer } from "./explorer-data";
import { button, close, explorerAt, grid, listAt, popup, prepare, reading, rested, row, title, until } from "./explorer-dom";
import { unmountAll } from "./helpers";
import { key, settle } from "./paper-dom";

const OVERVIEW = "sample_dt_overview_2024";
const SYNC = "sample_dt_sync_2023";
const FIND = "/corpus/search?q=twin";

beforeEach(prepare);

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

describe("the address", () => {
  it("keeps the popup over a sort and drops it with another choice, a new search or another page", async () => {
    const open = `&sel=${SYNC}&view=detail&read=${SYNC}`;
    const { router, place } = await listAt(`${FIND}${open}`);
    button("Year").click();
    await rested();
    expect([reading(), place()]).toEqual([SYNC, { path: `/corpus/search?q=twin&sort=year&sel=${SYNC}&view=detail&read=${SYNC}`, on: 0 }]);
    key(grid(), { key: "Home" });
    await rested();
    expect([popup(), place().path]).toEqual([null, `/corpus/search?q=twin&sort=year&sel=${OVERVIEW}`]);
    await router.push(`${FIND}${open}`);
    await rested();
    const box = document.querySelector('input[aria-label="Find papers"]') as HTMLInputElement;
    box.value = "state";
    box.dispatchEvent(new Event("input", { bubbles: true }));
    await rested();
    expect([popup(), place().path]).toEqual([null, "/corpus/search?q=state"]);
    await router.push(`${FIND}${open}`);
    await rested();
    (document.querySelector('[data-corpus-menu] [data-view-id="ledger"]') as HTMLElement).click();
    await rested();
    expect([popup(), place().path]).toEqual([null, `/corpus/ledger?sel=${SYNC}`]);
  });

  it("marks the row of a link without view, and opens nothing", async () => {
    await listAt(`${FIND}&sel=${SYNC}&read=${SYNC}`);
    expect([row(SYNC).getAttribute("aria-selected"), popup()]).toEqual(["true", null]);
  });
});

describe("a paper the list lacks", () => {
  const REASON = "This paper is not in this list.";
  const details = () => popup()?.querySelector("[data-popup-body]")?.textContent ?? null;
  const without = (citekey: string) => ROWS.filter((one) => one.citekey !== citekey);

  it.each(["/corpus/search?q=twin&", "/corpus/ledger?"])("is named with the reason by a link to %s, and closes onto the table", async (list) => {
    const { place } = await listAt(`${list}sel=gone&view=detail`);
    expect([popup()!.getAttribute("aria-label"), details(), reading()]).toEqual(["gone", REASON, null]);
    expect([document.activeElement, grid().hasAttribute("aria-activedescendant")]).toEqual([popup()!.querySelector("[data-popup-body]"), false]);
    close();
    await until(() => expect(popup()).toBeNull());
    expect([place(), document.activeElement]).toEqual([{ path: `${list}sel=gone`, on: 0 }, grid()]);
  });

  it.each(["Escape", "✕"])("opens the paper a link reads with no details behind, and %s closes it", async (way) => {
    const { place } = await listAt(`${FIND}&sel=gone&view=detail&read=${SYNC}`);
    expect([reading(), popup()!.getAttribute("aria-label"), button("‹ Details", popup()!)]).toEqual([SYNC, SYNC, undefined]);
    if (way === "✕") close();
    else key(document.activeElement!, { key: way });
    await until(() => expect(popup()).toBeNull());
    expect([place(), document.activeElement]).toEqual([{ path: `${FIND}&sel=gone`, on: 0 }, grid()]);
  });

  it("is not named while the list loads or could not", async () => {
    const link = `${FIND}&sel=gone&view=detail&read=${SYNC}`;
    for (const fail of ["never", "offline", 500] as const) {
      await explorerAt(1440, link, { fail });
      expect(popup()).toBeNull();
      unmountAll();
    }
    const { router } = await listAt("/corpus/search");
    await router.push(link);
    await settle();
    expect([useExplorerStore().state, popup()]).toEqual(["loading", null]);
    await rested();
    expect(reading()).toBe(SYNC);
  });

  it("is named by a link followed while its details were open over a list that has it", async () => {
    const plan: Parameters<typeof explorerServer>[0] = {};
    const { router } = await explorerAt(1440, `/corpus/search?sel=${SYNC}&view=detail`, plan);
    plan.rows = without(SYNC);
    await router.push(`${FIND}&sel=${SYNC}&view=detail`);
    await rested();
    expect(details()).toBe(REASON);
  });

  it.each(["", `&read=${SYNC}`])("closes the popup, with no reason, when the list read again has lost it%s", async (read) => {
    const plan: Parameters<typeof explorerServer>[0] = {};
    const { router } = await explorerAt(1440, `${FIND}&sel=${SYNC}&view=detail${read}`, plan);
    expect(popup()).not.toBeNull();
    const said: (string | null)[] = [];
    const seen = new MutationObserver(() => void said.push(details()));
    seen.observe(document.body, { childList: true, subtree: true });
    plan.rows = without(SYNC);
    useExplorerStore().retry();
    await rested();
    seen.disconnect();
    expect(said).not.toContain(REASON);
    expect([popup(), router.currentRoute.value.fullPath]).toEqual([null, `${FIND}&sel=${SYNC}`]);
    await router.push(`${FIND}&sel=${SYNC}&view=detail`);
    await rested();
    expect(details()).toBe(REASON);
  });

  it("closes the popup when a filter is chosen", async () => {
    const { place } = await listAt(`${FIND}&sel=${SYNC}&view=detail`);
    const status = document.querySelector("select") as HTMLSelectElement;
    status.value = "parsed";
    status.dispatchEvent(new Event("change"));
    await rested();
    expect([popup(), place().path]).toEqual([null, "/corpus/search?q=twin&status=parsed"]);
  });
});

describe("the full page from the popup", () => {
  const full = () => [...popup()!.querySelectorAll("a")].find((found) => found.textContent === "Open full page")!;

  it.each([[FIND, 5], ["/corpus/ledger?status=parsed", 3]])("lists the results of %s, whose way back is the table", async (list, count) => {
    const { router, place } = await listAt(list);
    title(SYNC).click();
    await rested();
    button("‹ Details", popup()!).click();
    await rested();
    button("Open paper", popup()!).click();
    await rested();
    const listed = useExplorerStore().key;
    full().click();
    await rested();
    expect(place()).toEqual({ path: `/paper/${SYNC}${list.slice(list.indexOf("?"))}&sel=${SYNC}`, on: 3 });
    expect([useExplorerStore().key, document.querySelectorAll('[data-reader-list] [role="option"]').length]).toEqual([listed, count]);
    router.back();
    await until(() => expect(reading()).toBe(SYNC));
    full().click();
    await rested();
    button("Results").click();
    await until(() => expect(grid()).not.toBeNull());
    expect([popup(), place(), document.activeElement]).toEqual([null, { path: `${list}&sel=${SYNC}`, on: 0 }, grid()]);
  });

  it("goes back to All papers after the reader's page was loaded again", async () => {
    const { router } = await listAt("/corpus/ledger");
    title(SYNC).click();
    await rested();
    full().click();
    await rested();
    useShellStore().readerFrom = null;
    button("Results").click();
    await until(() => expect(grid()).not.toBeNull());
    expect(router.currentRoute.value.fullPath).toBe(`/corpus/ledger?sel=${SYNC}`);
  });

  it("goes back to All papers with the paper last read chosen", async () => {
    const { router, place } = await listAt("/corpus/ledger");
    title(SYNC).click();
    await rested();
    full().click();
    await rested();
    (document.querySelector(`[data-reader-list] [data-citekey="${OVERVIEW}"]`) as HTMLElement).click();
    await rested();
    button("Results").click();
    await until(() => expect(grid()).not.toBeNull());
    expect([popup(), place()]).toEqual([null, { path: `/corpus/ledger?sel=${OVERVIEW}`, on: 0 }]);
    title(SYNC).click();
    await rested();
    full().click();
    await rested();
    (document.querySelector(`[data-reader-list] [data-citekey="${OVERVIEW}"]`) as HTMLElement).click();
    await rested();
    router.back();
    await until(() => expect(grid()).not.toBeNull());
    expect([popup(), place()]).toEqual([null, { path: `/corpus/ledger?sel=${OVERVIEW}`, on: 1 }]);
  });
});
