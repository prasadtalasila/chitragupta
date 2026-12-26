import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useExplorerStore } from "@/stores/explorer";

import { button, grid, listAt, popup, prepare, reading, rested, row, title, until } from "./explorer-dom";
import { unmountAll } from "./helpers";
import { key } from "./paper-dom";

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

  it("marks the row of a link without view, and opens nothing for a paper the list lacks", async () => {
    await listAt(`${FIND}&sel=${SYNC}&read=${SYNC}`);
    expect([row(SYNC).getAttribute("aria-selected"), popup()]).toEqual(["true", null]);
    unmountAll();
    await listAt(`${FIND}&sel=gone&view=detail&read=${SYNC}`);
    expect([popup(), document.querySelectorAll("[data-results-grid] [data-citekey]").length, grid().hasAttribute("aria-activedescendant")]).toEqual([null, 5, false]);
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
