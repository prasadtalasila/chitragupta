import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, hasHorizontalScroll, launch, paneFocused, stop, textOf } from "./harness";
import { placeholderRoom, topBarOverlaps } from "./page-checks";

const SURVEY = "content/drafts/dt-overview/survey.md";
const TITLE = "Digital Twins in Operation: What Keeps Them True, What Lets Them Drift, and How an Operator Can Tell";
const OVERVIEW = "sample_dt_overview_2024";
const WIDTHS = [320, 375, 390, 768, 899, 900, 1024, 1199, 1200, 1280, 1366, 1399, 1400, 1440, 1920];
const CRUMB = 'nav[aria-label="Breadcrumb"] [aria-current="page"]';

async function sized(page: Page, width: number): Promise<void> {
  await page.setViewport({ width, height: 800 });
  await page.waitForSelector(`body [data-tier="${width >= 1200 ? "wide" : width >= 900 ? "medium" : "narrow"}"]`);
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
}

async function clear(page: Page, width: number): Promise<void> {
  expect(await topBarOverlaps(page)).toEqual([]);
  expect(await hasHorizontalScroll(page)).toBe(false);
  if (width >= 900) expect(await placeholderRoom(page)).toBeGreaterThanOrEqual(0);
}

describe("the top bar under a long title", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: [OVERVIEW] });
    page = app.page;
    const file = join(app.project, SURVEY);
    writeFileSync(file, readFileSync(file, "utf8").replace(/^# .*$/m, `# ${TITLE}`));
    await sized(page, 1440);
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey"));
    await textOf(page, CRUMB, TITLE);
  });

  afterAll(() => app?.close());

  it.each(WIDTHS)("keeps every control clear of the others at %ipx", async (width) => {
    await sized(page, width);
    await clear(page, width);
  });

  it.each([900, 1200, 1400])("shows the genre whole at %ipx, since the title gives way first", async (width) => {
    await sized(page, width);
    const [genre, title] = await page.$$eval('nav[aria-label="Breadcrumb"] li > :last-child', (all) => all.map((found) => found.scrollWidth - found.clientWidth));
    expect(genre).toBe(0);
    expect(title).toBeGreaterThan(0);
  });

  it("follows the skip link to the content with one to the Agent pane", async () => {
    await page.reload();
    await textOf(page, CRUMB, TITLE);
    await page.waitForSelector("[data-pane-focus]");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => document.activeElement?.textContent)).toBe("Skip to the Agent pane");
    await page.keyboard.press("Enter");
    await paneFocused(page, "agent");
  });

  it("keeps them clear at 900px with Query chosen", async () => {
    await sized(page, 900);
    await page.locator("header [role=radio]::-p-text(Query)").click();
    await page.waitForFunction(() => (document.querySelector("header [role=search] input") as HTMLInputElement).placeholder === "Query your papers");
    await clear(page, 900);
    await page.locator("header [role=radio]::-p-text(Find)").click();
  });

  it("keeps them clear at 900px on a paper reached by a long search", async () => {
    await page.evaluate((hash) => (location.hash = hash), `#/paper/${OVERVIEW}?q=${"staleness ".repeat(20).trim().replaceAll(" ", "+")}`);
    await page.waitForSelector('[data-screen="reader"]');
    await sized(page, 900);
    await clear(page, 900);
  });

  it("keeps them clear at 900px on the reviews of a draft whose genre is long", async () => {
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/staleness-chapter/-/reviews"));
    await textOf(page, CRUMB, "Reviews");
    await clear(page, 900);
    const cut = await page.$$eval('nav[aria-label="Breadcrumb"] li > :last-child', (all) => all.map((found) => found.scrollWidth - found.clientWidth));
    expect([cut[0], cut[2]]).toEqual([0, 0]);
  });

  it("reports nothing wrong: no console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });

  it("keeps them clear at 900px while the server is away", async () => {
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey"));
    await textOf(page, CRUMB, TITLE);
    await stop(app.server);
    await textOf(page, "header", "Offline");
    await clear(page, 900);
  });
});
