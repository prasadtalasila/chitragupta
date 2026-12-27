import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const DIALOG = "[data-confirm-write]";

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready);
}

describe("the language on Scope and the references on Content, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(async () => {
    await app?.close();
  });

  it("sets the draft's language above Scope, whose file shows it at once", async () => {
    await go(page, "#/drafts/dt-overview/survey?step=language", "[data-change-language]");
    await page.waitForFunction(() => location.hash.includes("step=scope"));
    await page.click("[data-change-language]");
    await page.waitForSelector(`${DIALOG} [data-suggest]`);
    await page.locator(`${DIALOG} [data-suggest]::-p-text(en-IN)`).click();
    await page.waitForFunction((dialog) => document.querySelector(dialog)?.textContent?.includes("This records en-IN"), {}, DIALOG);
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`${DIALOG} [data-confirm-go]:not([disabled])`);
    await page.waitForFunction(() => document.querySelector("[data-language]")?.textContent === "Language: en-IN");
    await page.waitForFunction(() => document.querySelector("[data-read-side]")?.textContent?.includes("language: en-IN"));
    expect(app.problems).toEqual([]);
  });

  it("writes the references from the last item of Content's menu, under the heading the draft has", async () => {
    await go(page, "#/drafts/dt-overview/survey?step=references", '[data-step="content"] [data-read-side] h1');
    const file = join(app.project, SURVEY);
    const own = /^#+ (.*(?:References|Bibliography))$/m.exec(readFileSync(file, "utf-8"))?.[1] ?? "References";
    await page.click("[data-more]");
    await page.waitForSelector('[data-more-item="references"]', { visible: true });
    expect(await page.$$eval("[data-more-item]", (all) => all.at(-1)!.getAttribute("data-more-item"))).toBe("references");
    await page.click('[data-more-item="references"]');
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    expect(await page.$eval(`${DIALOG} input[name="heading"]`, (found) => (found as HTMLInputElement).value)).toBe(own);
    await page.click(`${DIALOG} input[name="heading"]`, { count: 3 });
    await page.type(`${DIALOG} input[name="heading"]`, "9. References");
    await page.waitForFunction((dialog) => document.querySelector(dialog)?.textContent?.includes("under `## 9. References`"), {}, DIALOG);
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    await page.click(`${DIALOG} [data-confirm-go]`);
    await page.waitForFunction(() => document.querySelector('[data-result-line]')?.textContent?.includes("Wrote the section 9. References."));
    await page.waitForFunction(() => [...document.querySelectorAll("[data-read-side] h2")].some((found) => found.textContent?.includes("9. References")));
    expect(readFileSync(file, "utf-8").match(/^#+ .*References$/gm)).toEqual(["## 9. References"]);
    expect(app.problems).toEqual([]);
  });
});
