import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { button, close, grid, listAt, popup, prepare, reading, resize, rested, row, title, until } from "./explorer-dom";
import { ROWS } from "./corpus-data";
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

const esc = () => key(document.activeElement!, { key: "Escape" });

describe("the papers table", () => {
  it.each(["/corpus/search", "/corpus/ledger"])("the table has the whole pane on %s", async (path) => {
    await listAt(path);
    expect(document.querySelector('[data-split], [role="tablist"][aria-label*="Details"], [data-details]')).toBeNull();
    expect([grid().closest("[data-popup-view]") !== null, popup()]).toEqual([true, null]);
  });

  it.each(["a click", "Enter"])("%s opens the popup, pushed so Back closes it", async (how) => {
    const { router, place } = await listAt(FIND);
    if (how === "Enter") {
      grid().focus();
      expect(key(grid(), { key: "Enter" }).defaultPrevented).toBe(false);
      key(grid(), { key: "ArrowDown" });
      await settle();
      key(grid(), { key: "ArrowDown" });
      await settle();
      expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
      expect(key(grid(), { key: "Enter" }).defaultPrevented).toBe(true);
    } else row(SYNC).click();
    await rested();
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}&view=detail`, on: 1 });
    expect(popup()!.getAttribute("aria-label")).toContain("State Synchronisation");
    expect(document.activeElement).toBe(popup()!.querySelector("[data-popup-body]"));
    expect(popup()!.querySelector("[data-popup-body] button")!.textContent).toBe("Open paper");
    router.back();
    await until(() => expect(popup()).toBeNull());
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
    expect(document.activeElement).toBe(grid());
  });

  it("the arrows move the choice while it is closed, and the row has the focus again after", async () => {
    const { place } = await listAt(FIND);
    row(OVERVIEW).click();
    await rested();
    esc();
    await until(() => expect(popup()).toBeNull());
    expect([document.activeElement, grid().getAttribute("aria-activedescendant")]).toEqual([grid(), "result-row-0"]);
    key(grid(), { key: "ArrowDown" });
    await settle();
    expect([row(SYNC).getAttribute("aria-selected"), popup()]).toEqual(["true", null]);
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
  });

  it("the title is a link that opens the paper in the popup, and a modified click opens its full page", async () => {
    const { place } = await listAt(FIND);
    expect([title(SYNC).getAttribute("href"), title(SYNC).tabIndex]).toEqual([`#/paper/${SYNC}?q=twin&sel=${SYNC}`, -1]);
    for (const held of ["ctrlKey", "metaKey", "shiftKey", "altKey"]) {
      const event = new MouseEvent("click", { bubbles: true, cancelable: true, [held]: true });
      let prevented = true;
      const follow = (sent: Event) => {
        prevented = sent.defaultPrevented;
        sent.preventDefault();
      };
      title(SYNC).addEventListener("click", follow, { once: true });
      title(SYNC).dispatchEvent(event);
      await rested();
      expect([prevented, place(), popup()]).toEqual([false, { path: FIND, on: 0 }, null]);
    }
    title(SYNC).focus();
    expect(document.activeElement).toBe(grid());
    title(SYNC).click();
    await rested();
    expect([reading(), place()]).toEqual([SYNC, { path: `${FIND}&sel=${SYNC}&view=detail&read=${SYNC}`, on: 1 }]);
    button("‹ Details", popup()!).click();
    await rested();
    expect([reading(), popup() !== null, place()]).toEqual([null, true, { path: `${FIND}&sel=${SYNC}&view=detail`, on: 1 }]);
    esc();
    await until(() => expect(popup()).toBeNull());
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
  });

  it("a double-click does nothing more than a click", async () => {
    const { place } = await listAt(FIND);
    for (const [target, clientX] of [[row(SYNC), 5], [title(SYNC), 500]] as const) {
      target.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, clientX, clientY: 5 }));
      target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
      await settle();
      target.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, clientX, clientY: 5 }));
      target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 2 }));
      target.dispatchEvent(new MouseEvent("dblclick", { bubbles: true, cancelable: true, detail: 2 }));
      await rested();
      expect(place().on).toBe(1);
      expect(popup()).not.toBeNull();
      close();
      await until(() => expect(popup()).toBeNull());
      expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
    }
  });

  it("Year and Status drop out before the table scrolls sideways", async () => {
    await listAt(FIND);
    const hidden = (role: string) => [...grid().querySelectorAll(role === "columnheader" ? `[role="${role}"]` : `[data-citekey="${SYNC}"] [role="${role}"]`)].map((cell) => /@\[[\d.]+rem\]:block/.exec(cell.className)?.[0] ?? null);
    for (const role of ["columnheader", "gridcell"]) expect(hidden(role)).toEqual([null, null, "@[32rem]:block", "@[37rem]:block", "@[44rem]:block"]);
    expect([...row(SYNC).children].map((cell) => cell.getAttribute("aria-colindex"))).toEqual(["1", "2", "3", "4", "5"]);
    expect(grid().className).not.toContain("min-w");
    expect(grid().parentElement!.className).toContain("@container");
  });
});

describe("the ways out of the popup", () => {
  it("✕ over a paper opened from the details leaves nothing for Back to open", async () => {
    const { router, place } = await listAt(FIND);
    row(SYNC).click();
    await rested();
    button("Open paper", popup()!).click();
    await rested();
    expect([reading(), place()]).toEqual([SYNC, { path: `${FIND}&sel=${SYNC}&view=detail&read=${SYNC}`, on: 2 }]);
    const seen: string[] = [];
    const stop = router.afterEach((to) => void seen.push(to.fullPath));
    close();
    close();
    await until(() => expect(popup()).toBeNull());
    stop();
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
    expect(seen).toEqual([`${FIND}&sel=${SYNC}`]);
  });

  it("goes back to the details and closes from there, each to the entry before", async () => {
    const { place } = await listAt(FIND);
    row(SYNC).click();
    await rested();
    button("Open paper", popup()!).click();
    await rested();
    esc();
    await until(() => expect(reading()).toBeNull());
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}&view=detail`, on: 1 });
    esc();
    await until(() => expect(popup()).toBeNull());
    expect(place().on).toBe(0);
  });

  it.each([`&view=detail`, `&view=detail&read=${SYNC}`])("closes one opened by a link, %s, in its own entry, with the focus on the table", async (rest) => {
    const { place } = await listAt(`${FIND}&sel=${SYNC}${rest}`);
    expect(popup()).not.toBeNull();
    close();
    await until(() => expect(popup()).toBeNull());
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
    expect(document.activeElement).toBe(grid());
  });

  it("closes to the paper that was open where the entry before was changed since", async () => {
    const { router, place } = await listAt(FIND);
    row(SYNC).click();
    await rested();
    router.back();
    await until(() => expect(popup()).toBeNull());
    key(grid(), { key: "Home" });
    await settle();
    router.forward();
    await until(() => expect(popup()).not.toBeNull());
    close();
    await until(() => expect(popup()).toBeNull());
    expect(place()).toEqual({ path: `${FIND}&sel=${SYNC}`, on: 0 });
  });
});

describe("the cards below 900px", () => {
  const card = (citekey: string) => document.querySelector(`[aria-label="Papers"] button[data-citekey="${citekey}"]`) as HTMLButtonElement;

  it("open the same popup, and have the focus again after", async () => {
    const { place } = await listAt("/corpus/search", 375);
    expect(document.querySelectorAll('[aria-label="Papers"] button')).toHaveLength(ROWS.length);
    card(SYNC).focus();
    card(SYNC).click();
    await rested();
    expect(place()).toEqual({ path: `/corpus/search?sel=${SYNC}&view=detail`, on: 1 });
    expect(popup()!.classList).toContain("bottom-2");
    expect(card(SYNC).closest("[data-popup-view]")).not.toBeNull();
    close();
    await until(() => expect(popup()).toBeNull());
    expect([document.activeElement, place()]).toEqual([card(SYNC), { path: `/corpus/search?sel=${SYNC}`, on: 0 }]);
  });

  it("have the focus on the chosen one where the popup opened over the table", async () => {
    await listAt(FIND);
    row(SYNC).click();
    await rested();
    resize(375);
    await rested();
    expect(popup()).not.toBeNull();
    close();
    await until(() => expect(popup()).toBeNull());
    expect(document.activeElement).toBe(card(SYNC));
  });
});
