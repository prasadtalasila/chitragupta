import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations } from "./harness";
import { clickTool } from "./page-checks";

const READ = "[data-read-side] [data-read]";
const LINE = "[data-result-line]";
const NEXT = "[data-next]";
const MISSING = "sample_dt_sync_2023";
const TOGGLE = "[data-console-toggle]";

function consoleOpen(page: Page): Promise<string | null> {
  return page.$eval(TOGGLE, (found) => found.getAttribute("aria-expanded"));
}

describe("the result line under the draft's toolbar", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024", "sample_dt_factory_2022", "sample_ml_anomaly_2023"] });
    page = app.page;
    await page.setViewport({ width: 1366, height: 768 });
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey"));
    await page.waitForSelector(`${READ} h1`, { visible: true });
  });

  afterAll(() => app?.close());

  it("leaves a missing citation to the next line as the draft opens, with the console folded", async () => {
    await page.waitForFunction((next) => document.querySelector(next)?.textContent?.includes("not in your library."), {}, NEXT);
    expect(await page.$eval(LINE, (found) => found.textContent!.trim())).toBe("");
    expect(await consoleOpen(page)).toBe("false");
  });

  it("goes to the missing citation in Read", async () => {
    await page.click(`${NEXT} [data-next-go]`);
    await page.waitForFunction((read) => {
      const target = document.querySelector(`${read} [data-target]`);
      if (!target) return false;
      const [box, pane] = [target.getBoundingClientRect(), document.querySelector(read)!.getBoundingClientRect()];
      return box.top >= pane.top - 1 && box.top < pane.bottom;
    }, {}, READ);
    expect(await page.$eval(`${READ} [data-target]`, (found) => found.innerHTML)).toContain(MISSING);
  });

  it("says a check's result without opening the console, and opens it at that run on Command", async () => {
    await clickTool(page, "gate");
    await page.waitForSelector(`${LINE} time`);
    expect(await consoleOpen(page)).toBe("false");
    expect(await page.$eval(`${LINE} [role="status"]`, (found) => found.textContent)).toContain("not parsed papers in your corpus");
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`${LINE} [data-result-command]`);
    await page.waitForFunction((toggle) => document.querySelector(toggle)?.getAttribute("aria-expanded") === "true" && document.activeElement?.matches("[data-entry]"), {}, TOGGLE);
    expect(await page.evaluate(() => document.activeElement!.textContent)).toContain("chitragupta draft gate");
    expect(await page.evaluate(() => localStorage.getItem("chitragupta.layout.console.open"))).toBeNull();
    await page.click(TOGGLE);
  });

  it("keeps to one short row on a phone, with Show it", async () => {
    await page.setViewport({ width: 390, height: 844 });
    await page.waitForSelector('[data-tier="narrow"]');
    await page.waitForSelector(`${LINE} [data-show-unknown]`, { visible: true });
    expect(await page.$(`${LINE} [data-result-command]`)).toBeNull();
    expect(await page.$eval(LINE, (found) => found.getBoundingClientRect().height)).toBeLessThanOrEqual(56);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
