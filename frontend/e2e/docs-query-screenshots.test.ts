import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { DESKTOP, foldConsole, launchSample, OVERVIEW, PAPERS, SECOND, shot, SHOTS, size, SLOW, SURVEY, WEB } from "./docs-shots";
import { type App, textOf } from "./harness";

const PAGE = "[data-query-page]";
const ADDRESS = "#/corpus/query?q=simulation+taxonomy";
const REPLY =
  `Thin evidence. One paper answers this. It says that a digital twin is more than a simulation: it is a model kept in step with its asset, and fed by what the asset reports [@${OVERVIEW}, p. 2]. ` +
  "No passage compares taxonomies of simulation.";

describe.skipIf(!SHOTS)("the docs' Query screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  const press = (name: string, within = PAGE) => page.locator(`${within} button::-p-text(${name})`).click();

  beforeAll(async () => {
    process.env.FAKE_CLAUDE_REPLY = REPLY;
    app = await launchSample({ papers: PAPERS });
    delete process.env.FAKE_CLAUDE_REPLY;
    page = app.page;
  }, SLOW);

  afterAll(() => app?.close());

  it("a query with its summary, Send to section and the Saved tab", { timeout: SLOW }, async () => {
    await size(page, DESKTOP, "wide");
    await textOf(page, "header", "Connected");
    await page.evaluate((to) => (location.hash = to), ADDRESS);
    await page.waitForSelector(`${PAGE} [data-citekey="${OVERVIEW}"] input[type=checkbox]`);
    await foldConsole(page);
    await press("Summarise with agent");
    await page.waitForSelector(`${PAGE} [data-summary-text]`);
    await press("Save");
    await page.locator(`${PAGE} button::-p-text(Saved ✓)`).wait();
    await shot(page, WEB, "query-desktop");
    await page.click(`${PAGE} input[type=checkbox]`);
    await press("Send to section…");
    await page.waitForSelector('[data-send-dialog] select[name="draft"] option:nth-child(2)');
    await page.select('[data-send-dialog] select[name="draft"]', SURVEY);
    await page.waitForSelector('[data-send-dialog] select[name="section"]:not(:disabled)');
    await page.select('[data-send-dialog] select[name="section"]', SECOND);
    await page.waitForSelector("[data-send-lines]");
    await shot(page, WEB, "query-send-desktop", "[data-send-dialog]");
    await press("Cancel", "[data-send-dialog]");
    await page.locator("[data-query-tabs] a::-p-text(Saved)").click();
    await page.waitForSelector(`${PAGE} [data-saved-row]`);
    await shot(page, WEB, "query-saved-desktop", '[data-pane="view"]', -1020);
    expect(app.problems).toEqual([]);
  });
});
