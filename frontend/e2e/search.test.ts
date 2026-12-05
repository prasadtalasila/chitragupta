import { renameSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";

import { type App, atWidth, focusedPane, hasHorizontalScroll, launch, paneFocused, seriousViolations, textOf } from "./harness";

const CORPUS = '[data-pane="corpus"]';
const ROWS = `${CORPUS} [role="option"]`;
const LISTBOX = `${CORPUS} [role="listbox"]`;
const COUNT = `${CORPUS} [data-corpus-count]`;
const STATUS = `${CORPUS} [role="status"]`;
const BOX = "[data-search-box]";
const PROMPT = "#agent-prompt";
const SYNC = "sample_dt_sync_2023";
const KEYS = ["sample_dt_overview_2024", SYNC, "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];

async function rowsShown(page: Page, count: number): Promise<string[]> {
  await page.waitForFunction((where, n) => document.querySelectorAll(where).length === n, {}, ROWS, count);
  return page.$$eval(ROWS, (rows) => rows.map((row) => row.textContent?.replace(/\s+/g, " ").trim() ?? ""));
}

async function controlK(page: Page): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.press("k");
  await page.keyboard.up("Control");
}

function inBox(page: Page): Promise<boolean> {
  return page.evaluate((box) => document.activeElement?.matches(box) ?? false, BOX);
}

async function searchFor(page: Page, query: string): Promise<void> {
  await page.focus(BOX);
  await page.keyboard.type(query);
}

// Quick-find's popup takes the first Esc while it is open, before the search's own steps.
async function closeQuickFind(page: Page): Promise<void> {
  if (!(await page.$("#quick-find"))) return;
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("#quick-find"));
}

async function cleared(page: Page): Promise<void> {
  if (await page.$eval(BOX, (box) => (box as HTMLInputElement).value !== "")) {
    await page.focus(BOX);
    await closeQuickFind(page);
    await page.keyboard.press("Escape");
  }
  await rowsShown(page, 5);
}

describe("the search box, on the sample project's papers", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ papers: KEYS });
    page = app.page;
    await textOf(page, "header", "Connected");
    await rowsShown(page, 5);
  });

  beforeEach(() => cleared(page));

  afterAll(() => app?.close());

  it("narrows the list to the papers that match, with their snippets, and holds the status at Parsed", async () => {
    await searchFor(page, "synchronisation");
    const rows = await rowsShown(page, 1);
    expect(rows[0]).toContain(SYNC);
    expect(await page.$eval(`${ROWS} p`, (snippet) => snippet.textContent)).toContain("Synchronisation");
    expect(await textOf(page, COUNT, "match")).toBe("1 paper matches");
    expect(await textOf(page, STATUS, "title alone")).toContain("1 parsed paper has no text on disk and was ranked on its title alone.");
    const status = `${CORPUS} [aria-labelledby="corpus-status-label corpus-status-parsed"]`;
    expect(await page.$eval(status, (button) => [button.getAttribute("aria-disabled"), button.textContent?.trim()])).toEqual(["true", "Parsed"]);
    await cleared(page);
  });

  it("puts back the five rows, their scroll and their active row on Esc, keeping focus in the box", async () => {
    await page.setViewport({ width: 1440, height: 380 });
    await rowsShown(page, 5);
    await page.focus(LISTBOX);
    for (const pressed of ["Home", "ArrowDown", "ArrowDown", "ArrowDown"]) await page.keyboard.press(pressed as never);
    const scrolled = await page.$eval(LISTBOX, (list) => {
      const scroller = list.parentElement as HTMLElement;
      scroller.scrollTop = scroller.scrollHeight;
      return scroller.scrollTop;
    });
    expect(scrolled).toBeGreaterThan(0);
    await controlK(page);
    await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
    await page.keyboard.type("synchronisation");
    await rowsShown(page, 1);
    await page.waitForSelector("#quick-find");
    await closeQuickFind(page);
    await page.keyboard.press("Escape");
    await rowsShown(page, 5);
    expect(await inBox(page)).toBe(true);
    expect(await page.$eval(BOX, (box) => (box as HTMLInputElement).value)).toBe("");
    await page.waitForFunction((list, top) => list && (document.querySelector(list)?.parentElement?.scrollTop ?? 0) === top, {}, LISTBOX, scrolled);
    expect(await page.$eval(LISTBOX, (list) => list.getAttribute("aria-activedescendant"))).toBe("corpus-row-3");
    expect(await textOf(page, COUNT, "papers")).toBe("5 papers");
    await page.keyboard.press("Escape");
    expect(await focusedPane(page)).toBe("corpus");
    await atWidth(page, 1440, "wide");
  });

  it("reaches the box from the prompt box with Ctrl+K, stopping the browser's own action", async () => {
    await page.evaluate(() => {
      const seen = window as unknown as { kept: boolean[] };
      seen.kept = [];
      window.addEventListener("keydown", (event) => event.key === "k" && seen.kept.push(event.defaultPrevented));
    });
    await page.focus(PROMPT);
    await controlK(page);
    await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
    expect(await page.evaluate(() => (window as unknown as { kept: boolean[] }).kept)).toEqual([true]);
  });

  it("leaves the prompt box on Esc without clearing the search, and a second Esc clears it", async () => {
    await searchFor(page, "synchronisation");
    await rowsShown(page, 1);
    await page.focus(PROMPT);
    await page.keyboard.press("Escape");
    await paneFocused(page, "agent");
    expect(await page.$$(ROWS)).toHaveLength(1);
    await page.keyboard.press("Escape");
    await rowsShown(page, 5);
  });

  it("says no paper matches, and shows the core's note for a word too short to search on", async () => {
    await searchFor(page, "zebra");
    expect(await textOf(page, STATUS, "No paper matches")).toContain("No paper matches “zebra”.");
    expect(await page.$(LISTBOX)).toBeNull();
    await cleared(page);
    await searchFor(page, "x");
    expect(await textOf(page, STATUS, "too short")).toContain("[note] too short to search on (dropped): x");
    expect(await textOf(page, COUNT, "match")).toBe("0 papers match");
    await cleared(page);
  });

  it("shows a refused search's words, and Try again searches once the ledger is back", async () => {
    const ledger = join(app.project, "content", "ledger.sqlite");
    app.expected.push("409 /api/draft/retrieve/search?q=synchronisation&k=4&chars=300");
    renameSync(ledger, `${ledger}.kept`);
    await searchFor(page, "synchronisation");
    expect(await textOf(page, STATUS, "corpus sync")).toContain("corpus sync");
    renameSync(`${ledger}.kept`, ledger);
    await page.$$eval(`${CORPUS} button`, (buttons) => (buttons.find((b) => b.textContent?.trim() === "Try again") as HTMLButtonElement).click());
    await rowsShown(page, 1);
    await cleared(page);
  });

  it.each([
    [1440, "wide"],
    [375, "narrow"],
  ] as const)("has no serious or critical axe-core violation with a search active at %ipx", async (width, tier) => {
    await atWidth(page, width, tier);
    await controlK(page);
    await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
    await page.keyboard.type("synchronisation");
    await textOf(page, COUNT, "match");
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    await closeQuickFind(page);
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await atWidth(page, 1440, "wide");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
