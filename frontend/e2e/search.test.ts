import { renameSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, paneFocused, seriousViolations, textOf } from "./harness";

const BOX = "[data-search-box]";
const PROMPT = "#agent-prompt";
const SAID = "[data-search-said]";
const LOG = "[data-console-log]";
const SYNC = "sample_dt_sync_2023";
const KEYS = ["sample_dt_overview_2024", SYNC, "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];

async function controlK(page: Page): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.press("k");
  await page.keyboard.up("Control");
}

async function searchFor(page: Page, query: string): Promise<void> {
  await page.focus(BOX);
  await page.keyboard.type(query);
}

function said(page: Page, expected: string): Promise<string> {
  return textOf(page, SAID, expected);
}

function lastEntry(page: Page): Promise<string> {
  return page.$eval(LOG, (log) => log.querySelector("article:last-of-type")?.textContent ?? "");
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
  await page.waitForFunction((box, where) => (document.querySelector(box) as HTMLInputElement).value === "" && document.querySelector(where)?.textContent === "", {}, BOX, SAID);
}

describe("the search box, on the sample project's papers", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ papers: KEYS });
    page = app.page;
    await textOf(page, "header", "Connected");
  });

  beforeEach(() => cleared(page));

  afterAll(() => app?.close());

  it("counts the papers that match, asking for every parsed paper, and logs the search to the console", async () => {
    await searchFor(page, "synchronisation");
    expect(await said(page, "match")).toBe("1 paper matches. 0 matches in the conversation.");
    const entry = await lastEntry(page);
    expect(entry).toContain("$ chitragupta draft retrieve search synchronisation --k 4 --chars 300");
    expect(entry).toContain(`Citekey: ${SYNC}`);
    expect(entry).toContain("Missing parsed: 1");
    await cleared(page);
    await searchFor(page, "twin");
    expect(await said(page, "match")).toMatch(/^[2-4] papers match\./);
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
    await said(page, "1 paper matches");
    await page.focus(PROMPT);
    await page.keyboard.press("Escape");
    await paneFocused(page, "agent");
    expect(await page.$eval(BOX, (box) => (box as HTMLInputElement).value)).toBe("synchronisation");
    expect(await page.$eval(SAID, (found) => found.textContent)).toContain("1 paper matches");
    await page.keyboard.press("Escape");
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLInputElement).value === "", {}, BOX);
  });

  it("says no paper matches, and logs the core's note for a word too short to search on", async () => {
    await searchFor(page, "zebra");
    expect(await said(page, "match")).toBe("0 papers match. 0 matches in the conversation.");
    await cleared(page);
    await searchFor(page, "x");
    await said(page, "match");
    await page.waitForFunction((log) => document.querySelector(log)?.textContent?.includes("too short"), {}, LOG);
    expect(await lastEntry(page)).toContain("[note] too short to search on (dropped): x");
  });

  it("logs a refused search's words as failed, and searches once the ledger is back", async () => {
    const ledger = join(app.project, "content", "ledger.sqlite");
    app.expected.push("409 /api/draft/retrieve/search?q=synchronisation&k=4&chars=300");
    renameSync(ledger, `${ledger}.kept`);
    await searchFor(page, "synchronisation");
    await page.waitForSelector(`${LOG} article[data-failed]:last-of-type`);
    expect(await lastEntry(page)).toContain("corpus sync");
    expect(await page.$eval(SAID, (found) => found.textContent)).toBe("");
    renameSync(`${ledger}.kept`, ledger);
    await cleared(page);
    await searchFor(page, "synchronisation");
    expect(await said(page, "match")).toContain("1 paper matches");
  });

  it.each([
    [1440, "wide"],
    [375, "narrow"],
  ] as const)("has no serious or critical axe-core violation with a search active at %ipx", async (width, tier) => {
    await atWidth(page, width, tier);
    await controlK(page);
    await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
    await page.keyboard.type("synchronisation");
    await said(page, "match");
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
