import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const PAPER = "sample_dt_sync_2023";
const SUMMARY = "[data-usage-summary]";

async function summary(page: Page): Promise<string> {
  await page.waitForSelector(SUMMARY);
  return page.$eval(SUMMARY, (found) => found.textContent ?? "");
}

describe("a Usage answer's links, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("opens a citation with its chip marked in view, and leads back to the same answer", async () => {
    await page.evaluate(() => (location.hash = "#/corpus/usage"));
    await page.waitForSelector("[data-usage-form] #usage-paper");
    await page.type("#usage-paper", PAPER);
    await page.click("[data-usage-form] button[type=submit]");
    await page.waitForSelector("[data-cited] a");
    const before = await summary(page);
    await page.click("[data-cited] a");
    await page.waitForSelector(`[data-read] .draft-cite[data-marked][data-citekey="${PAPER}"]`);
    await page.waitForSelector("[data-citation-steps]");
    const inView = await page.waitForFunction(
      () => {
        const reader = document.querySelector("[data-read]")!.getBoundingClientRect();
        return [...document.querySelectorAll("[data-read] [data-marked]")].some((chip) => {
          const box = chip.getBoundingClientRect();
          return box.height > 0 && box.top >= reader.top && box.bottom <= reader.bottom;
        });
      },
      { timeout: 10_000 },
    );
    expect(await inView.jsonValue()).toBe(true);
    expect(await page.$eval("[data-citation-steps]", (found) => found.textContent ?? "")).toMatch(/^Citation \d+ of \d+/);
    await page.click("a[data-usage-back]");
    await page.waitForSelector("[data-cited] a");
    expect(await summary(page)).toBe(before);
    expect(await page.evaluate(() => location.hash)).toContain(`paper=${PAPER}`);
    expect(app.problems).toEqual([]);
  });
});
