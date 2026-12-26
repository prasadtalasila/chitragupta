import { writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";

const DRAFTS = "content/drafts/dt-overview";
const PANE = '[data-pane="step"]';
const HEADING = `${PANE} [data-screen-heading]`;
const READ = "[data-read-side] [data-read]";
const TITLED = "#/drafts/dt-overview/staleness-chapter";
const TITLE = "Chapter 3: Staleness, and Why a Twin Must Know Its Own Age";
const WIDTHS = [
  [1440, "wide"],
  [1024, "medium"],
  [390, "narrow"],
] as const;

async function open(page: Page, hash: string, heading: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await textOf(page, HEADING, heading);
  await page.waitForSelector(`${READ} > *`, { visible: true });
}

function drawn(page: Page, selector: string): Promise<boolean> {
  return page.$eval(selector, (found) => found.getBoundingClientRect().height > 2);
}

async function sound(page: Page): Promise<void> {
  expect(await hasHorizontalScroll(page)).toBe(false);
  expect(await seriousViolations(page)).toEqual([]);
}

describe("a draft's title", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024"] });
    page = app.page;
    writeFileSync(join(app.project, DRAFTS, "staleness-tutorial.md"), "Some words.\n\nSome more.\n");
  });

  afterAll(() => app?.close());

  it.each(WIDTHS)("is shown once at %ipx, by the draft itself, with the toolbar at the pane's top", async (width, tier) => {
    await atWidth(page, width, tier);
    await open(page, TITLED, TITLE);
    expect(await drawn(page, HEADING)).toBe(false);
    expect(await page.$eval(`${READ} h1`, (found) => found.textContent)).toBe(TITLE);
    const gap = await page.$eval(PANE, (pane) => pane.querySelector('[role="toolbar"]')!.getBoundingClientRect().top - pane.getBoundingClientRect().top);
    expect(gap).toBeLessThanOrEqual(16);
    await sound(page);
  });

  it.each(WIDTHS)("keeps the way back to the Usage results at %ipx", async (width, tier) => {
    await atWidth(page, width, tier);
    await open(page, `${TITLED}?usage=x`, TITLE);
    expect(await drawn(page, "[data-usage-back]")).toBe(true);
    expect(await drawn(page, HEADING)).toBe(false);
    await sound(page);
  });

  it.each(WIDTHS)("is the file's name above a draft with no title at %ipx", async (width, tier) => {
    await atWidth(page, width, tier);
    await open(page, "#/drafts/dt-overview/staleness-tutorial", "staleness-tutorial");
    expect(await drawn(page, HEADING)).toBe(true);
    await sound(page);
  });

  it("reports nothing wrong: no console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
