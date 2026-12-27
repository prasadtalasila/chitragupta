import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, paneFocused, seriousViolations, textOf } from "./harness";

const BOX = "[data-search-box]";
const PROMPT = "#agent-prompt";
const LOG = "[data-console-log]";
const POPUP = "#quick-find";
const SYNC = "sample_dt_sync_2023";
const KEYS = ["sample_dt_overview_2024", SYNC, "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];

async function controlK(page: Page): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.press("k");
  await page.keyboard.up("Control");
  await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
}

function valueOf(page: Page): Promise<string> {
  return page.$eval(BOX, (box) => (box as HTMLInputElement).value);
}

function chosen(page: Page): Promise<string | undefined> {
  return page.$eval('[role="search"] [role="radio"][aria-checked="true"]', (found) => found.textContent?.trim());
}

describe("the top bar's box, on the sample project's papers", () => {
  let app: App;
  let page: Page;
  const searches: string[] = [];

  beforeAll(async () => {
    app = await launch({ papers: KEYS });
    page = app.page;
    page.on("request", (request) => request.url().includes("/retrieve/search") && searches.push(request.url()));
    await textOf(page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it("reaches the box from the prompt box with Ctrl+K, stopping the browser's own action, and Find is chosen", async () => {
    await page.evaluate(() => {
      const seen = window as unknown as { kept: boolean[] };
      seen.kept = [];
      window.addEventListener("keydown", (event) => event.key === "k" && seen.kept.push(event.defaultPrevented));
    });
    await page.focus(PROMPT);
    await controlK(page);
    expect(await page.evaluate(() => (window as unknown as { kept: boolean[] }).kept)).toEqual([true]);
    expect(await chosen(page)).toBe("Find");
  });

  it("closes the popup, then empties the box, then leaves it on Esc", async () => {
    await page.keyboard.type("synchronisation");
    await page.waitForSelector(POPUP);
    await page.keyboard.press("Escape");
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, POPUP);
    expect(await valueOf(page)).toBe("synchronisation");
    await page.keyboard.press("Escape");
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLInputElement).value === "", {}, BOX);
    await page.keyboard.press("Escape");
    await page.waitForFunction((prompt) => document.activeElement?.matches(prompt), {}, PROMPT);
    await page.keyboard.press("Escape");
    await paneFocused(page, "agent");
  });

  it("shows every match in Find on Enter, and never ranks the papers while typing", async () => {
    await controlK(page);
    await page.keyboard.type("twin");
    await page.waitForSelector(POPUP);
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => location.hash === "#/corpus/search?q=twin");
    expect(searches).toEqual([]);
  });

  it("sends a query to the Query page, logs it, and goes back to Find", async () => {
    await controlK(page);
    await page.keyboard.press("Escape");
    await page.locator('[role="search"] [role="radio"]::-p-text(Query)').click();
    await page.keyboard.type("synchronisation");
    await textOf(page, POPUP, "Query the papers for synchronisation");
    await page.keyboard.press("Enter");
    await page.waitForSelector(`[data-query-page] [data-citekey="${SYNC}"]`);
    expect(await page.evaluate(() => location.hash)).toBe("#/corpus/query?q=synchronisation");
    expect([await chosen(page), await valueOf(page)]).toEqual(["Find", ""]);
    expect(await page.$eval(LOG, (log) => log.textContent)).toContain("$ chitragupta draft query run synchronisation");
  });

  it.each([
    [1440, "wide"],
    [375, "narrow"],
  ] as const)("has no serious or critical axe-core violation with either popup open at %ipx", async (width, tier) => {
    await atWidth(page, width, tier);
    await controlK(page);
    await page.keyboard.type("twin");
    await page.waitForSelector(POPUP);
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator('[role="search"] [role="radio"]::-p-text(Query)').click();
    await textOf(page, POPUP, "Query the papers for twin");
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator('[role="search"] [role="radio"]::-p-text(Find)').click();
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await atWidth(page, 1440, "wide");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
