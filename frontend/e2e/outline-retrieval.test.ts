import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { chooseOverview, go, OVERVIEW, PAPERS } from "./docs-shots";
import { type App, launch } from "./harness";

const DIALOG = "[data-confirm-write]";

describe("Retrieval beside the outline, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["--paragraphs", OVERVIEW, ...PAPERS], start: "" });
    page = app.page;
    await go(page, "#/drafts/dt-overview/survey?step=outline&retrieval=open", "#retrieval-query");
  });

  afterAll(async () => {
    await app?.close();
  });

  it("records a search in the dossier's log once it is ticked and confirmed, and shows its results", async () => {
    const log = join(app.project, "content", "dossiers", "dt-overview", "survey", "retrieval.md");
    const before = existsSync(log) ? readFileSync(log, "utf8") : "";
    await page.click("[data-record-search]");
    await page.type("#retrieval-query", "state synchronisation");
    await page.click("[data-retrieval-form] button[type=submit]");
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    expect(existsSync(log) ? readFileSync(log, "utf8") : "").toBe(before);
    await page.click(`${DIALOG} [data-confirm-go]`);
    await page.waitForFunction(() => /[1-9]\d* retrieval calls? logged/.test(document.querySelector("[data-retrieval-told]")?.textContent ?? ""));
    await page.waitForSelector("[data-hit] [data-pick]");
    expect(readFileSync(log, "utf8")).toContain("state synchronisation");
    await page.click("[data-record-search]");
    expect(app.problems).toEqual([]);
  });

  it("closes Retrieval with its button and gives back the search and the paper's place", async () => {
    await page.setViewport({ width: 1440, height: 560 });
    await page.click("[data-hit] [data-read-hit]");
    await page.waitForSelector("[data-back-to-hits]");
    await page.click("[data-back-to-hits]");
    await chooseOverview(page);
    const place = () => page.$eval('[data-retrieval-pane] [role="feed"]', (feed) => feed.parentElement!.scrollTop);
    await page.$eval('[data-retrieval-pane] [role="feed"]', (feed) => (feed.parentElement!.scrollTop = 300));
    await page.waitForFunction(() => document.querySelector('[data-retrieval-pane] [role="feed"]')!.parentElement!.scrollTop > 0);
    const at = await place();
    const depth = await page.evaluate(() => history.length);
    await page.click("[data-retrieval-toggle]");
    await page.waitForFunction(() => !document.querySelector("[data-retrieval-pane]")!.checkVisibility());
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-retrieval-toggle"))).toBe(true);
    await page.keyboard.press("Enter");
    await page.waitForSelector('[data-retrieval-pane] [role="feed"]', { visible: true });
    expect(Math.abs((await place()) - at)).toBeLessThan(5);
    expect(await page.evaluate(() => document.activeElement?.getAttribute("data-retrieval-tab"))).toBe("paper");
    expect(await page.evaluate(() => history.length)).toBe(depth);
    await page.locator('[data-retrieval-tab="search"]').click();
    expect(await page.$$eval("[data-hit]", (found) => found.length)).toBeGreaterThan(0);
    expect(app.problems).toEqual([]);
  });

  it("gives back the search's own place", async () => {
    await page.click("[data-retrieval-options] summary");
    await page.$eval("[data-retrieval]", (list) => (list.scrollTop = 200));
    await page.click("[data-retrieval-toggle]");
    await page.click("[data-retrieval-toggle]");
    await page.waitForSelector("#retrieval-query", { visible: true });
    expect(await page.$eval("[data-retrieval]", (list) => list.scrollTop)).toBe(200);
    expect(app.problems).toEqual([]);
  });
});
