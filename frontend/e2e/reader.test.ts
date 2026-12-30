import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, seriousViolations, textOf } from "./harness";

const KEYS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const OVERVIEW = "sample_dt_overview_2024";
const SYNC = "sample_dt_sync_2023";
const FACTORY = "sample_dt_factory_2022";
const GRID = "[data-results-grid]";
const SCROLLER = "[data-results-scroller]";
const LIST = "[data-reader-list]";
const LISTED = "q=twin&status=parsed&sort=year";
const SHORT = 370;
const DRAFTS_LISTED = "[data-draft-chooser] option:nth-child(2)";

// A new screen's heading takes focus a tick after the route changes: wait for it before moving focus.
async function visit(page: Page, hash: string, screen: string): Promise<void> {
  const moved = (await page.$(`[data-screen="${screen}"]`)) === null;
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(`[data-screen="${screen}"] [data-screen-heading]`);
  if (moved) await page.waitForFunction(() => document.activeElement?.hasAttribute("data-screen-heading"));
}

async function rowsAre(page: Page, count: number): Promise<void> {
  await page.waitForFunction((grid, n) => document.querySelectorAll(`${grid} [role="row"][data-citekey]`).length === n, {}, GRID, count);
}

// Search, sort by year, filter by status, scroll, select, open its full page, then two moves in R1's list.
async function openFromTheTable(page: Page): Promise<number> {
  await visit(page, `#/corpus/search?${LISTED}`, "corpus");
  await rowsAre(page, 4);
  await page.focus(GRID);
  await page.keyboard.press("Home");
  await page.keyboard.press("ArrowDown");
  await page.waitForFunction(() => location.hash.includes("sel=sample_dt_sync_2023"));
  const scrolled = await page.$eval(SCROLLER, (scroller) => {
    scroller.scrollTop = scroller.scrollHeight;
    return scroller.scrollTop;
  });
  expect(scrolled).toBeGreaterThan(0);
  await page.keyboard.press("Enter");
  await page.locator("[data-detail-popup] button::-p-text(Open paper)").click();
  await page.waitForSelector("[data-detail-popup] [data-write-summary]");
  await page.locator("[data-detail-popup] a::-p-text(Open full page)").click();
  await page.waitForSelector(`[data-screen="reader"] ${LIST} [aria-current="true"][data-citekey="${SYNC}"]`);
  await page.waitForFunction(() => document.activeElement?.hasAttribute("data-screen-heading"));
  await page.focus(LIST);
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");
  await page.waitForFunction((key) => location.hash.startsWith(`#/paper/${key}?`), {}, OVERVIEW);
  return scrolled;
}

async function restored(page: Page, scrolled: number): Promise<void> {
  await page.waitForSelector(`[data-screen="corpus"] ${GRID} [aria-selected="true"][data-citekey="${OVERVIEW}"]`);
  await page.waitForFunction(() => location.hash.includes("sel=sample_dt_overview_2024"));
  const hash = await page.evaluate(() => location.hash);
  expect(hash).toBe(`#/corpus/search?${LISTED}&sel=${OVERVIEW}`);
  expect(await page.$$eval(`${GRID} [role="columnheader"]`, (heads) => heads.map((head) => head.getAttribute("aria-sort")))).toEqual(["none", "none", "none", "ascending", "none"]);
  const top = await page.$eval(SCROLLER, (scroller) => scroller.scrollTop);
  expect(Math.abs(top - scrolled)).toBeLessThanOrEqual(36);
  await page.waitForFunction((grid) => document.activeElement?.matches(grid), {}, GRID);
}

describe("R1 and its ways back, on the sample project's papers", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ papers: KEYS, start: "" });
    page = app.page;
    await page.setViewport({ width: 1440, height: SHORT });
  });

  afterAll(() => app?.close());

  it.each([
    ["← Results", (p: Page) => p.locator("[data-results-back]").click()],
    ["⤢ Table", (p: Page) => p.locator('[aria-label="Table: back to the results"]').click()],
    ["the breadcrumb", (p: Page) => p.locator('nav[aria-label="Breadcrumb"] a::-p-text(Find)').click()],
    ["Back", (p: Page) => p.goBack().then(() => undefined)],
    ["Esc", async (p: Page) => {
      await p.focus(LIST);
      await p.keyboard.press("Escape");
    }],
  ])("returns by %s to the same query, filter, sort, scroll and selection (X5, X6)", async (_name, goBack) => {
    const scrolled = await openFromTheTable(page);
    await textOf(page, 'nav[aria-label="Breadcrumb"]', "“twin”");
    await goBack(page);
    await restored(page, scrolled);
  });

  it("loads one paper for a walk through the list, and leaves R1 in one Back (X4)", async () => {
    await visit(page, `#/paper/${FACTORY}`, "reader");
    const requests: string[] = [];
    page.on("request", (request) => requests.push(new URL(request.url()).pathname));
    await page.waitForFunction((list) => document.querySelectorAll(`${list} [role="option"]`).length === 5, {}, LIST);
    await page.focus(LIST);
    for (let press = 0; press < 30; press += 1) await page.keyboard.press("ArrowDown");
    await page.waitForFunction(() => location.hash.startsWith("#/paper/sample_std_interop_2021"));
    await textOf(page, '[data-pane="paper"]', "sample_std_interop_2021");
    expect(requests.filter((path) => path === "/api/paper")).toHaveLength(1);
    await page.goBack();
    await page.waitForSelector('[data-screen="corpus"]');
  });

  it("keeps its list on a reload", async () => {
    await visit(page, `#/paper/${SYNC}?q=twin&sel=${SYNC}`, "reader");
    await page.waitForSelector(DRAFTS_LISTED);
    await page.reload();
    await page.waitForSelector(`${LIST} [aria-current="true"][data-citekey="${SYNC}"]`);
    expect(await page.$$eval(`${LIST} [role="option"]`, (rows) => rows.length)).toBe(4);
  });

  it("puts the list in a drawer at 1024px, with Prev and Next", async () => {
    await atWidth(page, 1024, "medium");
    await visit(page, `#/paper/${SYNC}?q=twin&sel=${SYNC}`, "reader");
    await page.locator('[aria-label="Next paper"]').click();
    await page.waitForFunction(() => location.hash.startsWith("#/paper/sample_ml_anomaly_2023"));
    await page.locator('[aria-label="Previous paper"]').click();
    await page.waitForFunction(() => location.hash.startsWith("#/paper/sample_dt_sync_2023"));
    await page.locator("button::-p-text(Results 4)").click();
    await page.waitForSelector(`[role="dialog"] ${LIST}`);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
  });

  it("fills the screen with the reader at 375px, and ← returns", async () => {
    await atWidth(page, 375, "narrow");
    await visit(page, `#/paper/${SYNC}?q=twin&sel=${SYNC}`, "reader");
    await textOf(page, '[data-pane="paper"]', SYNC);
    await page.locator("[data-results-back]").click();
    await page.waitForSelector('[data-screen="corpus"]');
    await page.setViewport({ width: 1440, height: SHORT });
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in R1 in the %s theme", async (theme) => {
    await page.setViewport({ width: 1440, height: 900 });
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.evaluate((to) => (location.hash = to), `#/paper/${OVERVIEW}?q=twin&sel=${OVERVIEW}`);
    await page.waitForSelector(DRAFTS_LISTED);
    await page.reload();
    await page.waitForSelector(`${LIST} [aria-current="true"]`);
    await textOf(page, '[data-pane="paper"]', "passages");
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("reports nothing wrong", () => {
    expect(app.problems).toEqual([]);
  });
});
