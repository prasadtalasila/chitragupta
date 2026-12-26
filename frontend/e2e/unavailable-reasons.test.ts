import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const SURVEY = "#/drafts/dt-overview/survey";
const TOOLBAR = '[role="toolbar"][aria-label="Draft"]';
const SAVE_FIRST = "Save first: the agent reads the saved file";
const WIDTHS = [
  [1440, "wide"],
  [1024, "medium"],
  [390, "narrow"],
] as const;

async function readsWell(page: Page): Promise<void> {
  for (const dark of [false, true]) {
    await page.evaluate((on) => document.documentElement.classList.toggle("dark", on), dark);
    expect(await seriousViolations(page), dark ? "dark" : "light").toEqual([]);
  }
  await page.evaluate(() => document.documentElement.classList.remove("dark"));
  expect(await hasHorizontalScroll(page)).toBe(false);
}

describe("a button that is unavailable, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["--paragraphs", PAPERS[0]!, ...PAPERS] });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("shows above the paragraphs why Pick is off, on a phone", async () => {
    await atWidth(page, 390, "narrow");
    await page.evaluate((to) => (location.hash = to), `${SURVEY}?step=retrieval`);
    await page.locator("#retrieval-query").fill("digital twin");
    await page.locator("[data-retrieval-form] button[type=submit]").click();
    await page.waitForSelector("[data-hit] [data-pick]");
    const said = await page.$eval("[data-hit] [data-pick]", (pick) => {
      const line = document.getElementById(pick.getAttribute("aria-describedby")!)!;
      const box = line.getBoundingClientRect();
      return { text: line.innerText, seen: document.elementFromPoint(box.left + 2, box.top + box.height / 2) === line };
    });
    expect(said).toEqual({ text: "Pick is unavailable: choose a section in the outline first.", seen: true });
    await readsWell(page);
  });

  it.each(WIDTHS)("keeps the toolbar to one row at %ipx with Revise's reason in it or in its menu", async (width, tier) => {
    await page.evaluate((to) => (location.hash = to), SURVEY);
    await page.reload();
    await atWidth(page, width, tier);
    await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
    await page.waitForSelector("[data-edit-side] .cm-content");
    const height = () => page.$eval(TOOLBAR, (found) => found.getBoundingClientRect().height);
    const before = await height();
    await page.focus("[data-edit-side] .cm-content");
    await page.keyboard.type("x");
    await page.waitForFunction((bar) => document.querySelector(`${bar} [data-revise]:disabled`) ?? document.querySelector(`${bar} [data-more]`), {}, TOOLBAR);
    if (!(await page.$(`${TOOLBAR} [data-revise]`))) await page.locator(`${TOOLBAR} [data-more]`).click();
    await page.waitForFunction((words) => {
      const revise = document.querySelector('[data-revise], [data-more-item="revise"]');
      const line = document.getElementById(revise?.getAttribute("aria-describedby") ?? "");
      return line?.checkVisibility() && line.innerText === words;
    }, {}, SAVE_FIRST);
    expect(await height()).toBe(before);
    await readsWell(page);
    expect(app.problems).toEqual([]);
  });
});
