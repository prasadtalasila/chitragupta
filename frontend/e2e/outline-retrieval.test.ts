import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { chooseOverview, go, OVERVIEW, PAPERS } from "./docs-shots";
import { type App, atWidth, launch } from "./harness";

// The px of a line of the reader: a passage is placed before it is measured.
const LINE = 24;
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
    const place = () =>
      page.$eval('[data-retrieval-pane] [role="feed"]', (feed) => {
        const { top } = feed.parentElement!.getBoundingClientRect();
        const first = [...feed.querySelectorAll("[data-passage]")].map((found) => ({ words: found.textContent, box: found.getBoundingClientRect() })).filter(({ box }) => box.bottom > top).sort((a, b) => a.box.top - b.box.top)[0]!;
        return { words: first.words, above: top - first.box.top };
      });
    await page.$eval('[data-retrieval-pane] [role="feed"]', (feed) => (feed.parentElement!.scrollTop = 300));
    await page.waitForFunction(() => document.querySelector('[data-retrieval-pane] [role="feed"]')!.parentElement!.scrollTop > 0);
    const at = await place();
    const depth = await page.evaluate(() => history.length);
    await page.click("[data-retrieval-toggle]");
    await page.waitForFunction(() => !document.querySelector("[data-retrieval-pane]")!.checkVisibility());
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-retrieval-toggle"))).toBe(true);
    await page.keyboard.press("Enter");
    await page.waitForSelector('[data-retrieval-pane] [role="feed"]', { visible: true });
    const back = await place();
    expect(back.words).toBe(at.words);
    expect(Math.abs(back.above - at.above)).toBeLessThan(LINE);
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

  it.each([[1024, "medium"], [390, "narrow"]] as const)("shows Retrieval or the outline, one at a time, at %ipx, and the outline when Outline is chosen", async (width, tier) => {
    await atWidth(page, width, tier);
    await go(page, "#/drafts/dt-overview/survey?step=outline", "[data-retrieval-toggle][aria-pressed=false]");
    await page.waitForSelector("[data-outline-absent]", { visible: true });
    const lists = () => page.$$eval('[data-outline-page] [role="tablist"]', (found) => found.filter((each) => each.checkVisibility()).map((each) => each.getAttribute("aria-label")));
    expect(await lists()).toEqual([]);
    await page.click("[data-retrieval-toggle]");
    await page.waitForSelector("[data-retrieval-tab]", { visible: true });
    expect(await lists()).toEqual(["Retrieval"]);
    expect(await page.$eval("[data-outline-half]", (half) => half.checkVisibility())).toBe(false);
    if (tier === "narrow") {
      await page.locator('[aria-label="Screens"] [role="tab"]::-p-text(Steps)').click();
      await page.locator('[data-step-id="outline"]').click();
    } else {
      await page.locator('[data-group-icon="prepare"]').click();
      await page.locator('[data-step-id="outline"]').click();
    }
    await page.waitForSelector("[data-outline-half]", { visible: true });
    expect(await page.$eval("[data-retrieval-half]", (half) => half.checkVisibility())).toBe(false);
    expect(await page.evaluate(() => location.hash)).not.toContain("retrieval=");
    expect(app.problems).toEqual([]);
  });
});
