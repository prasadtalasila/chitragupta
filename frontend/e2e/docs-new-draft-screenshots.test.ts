import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import { confirmWrite, DESKTOP, go, launchSample, NARROW, shot, SHOTS, size, SLOW, WEB } from "./docs-shots";
import type { App } from "./harness";

describe.skipIf(!SHOTS)("the docs' new-draft screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launchSample({ papers: ["sample_dt_overview_2024"] });
    page = app.page;
    await size(page, DESKTOP, "wide");
  }, SLOW);

  afterAll(() => app?.close());

  it("the new-draft dialog's Outline step, then the draft page with its step strip", { timeout: SLOW }, async () => {
    const dialog = '[role="dialog"]';
    await go(page, "#/", '[data-screen="landing"] [data-screen-heading]');
    await page.click("[data-new-draft]");
    await page.waitForSelector('[role="dialog"] [data-genre="survey"]');
    await page.click('[data-genre="survey"]');
    await page.waitForSelector(`${dialog} textarea`);
    await page.type(`${dialog} input`, "Twin state at the edge");
    await page.type(`${dialog} textarea`, "How a digital twin keeps its state true at the edge");
    await page.locator(`${dialog} [role="tab"]::-p-text(Advanced)`).click();
    await page.locator(`${dialog} [role="tab"]::-p-text(4 Outline)`).click();
    await page.waitForSelector(`${dialog} table`);
    await page.type(`${dialog} input[aria-label="Section 1: heading"]`, "Why state drifts");
    await page.type(`${dialog} textarea[aria-label="Section 1: brief"]`, "Why an edge twin lags");
    await page.type(`${dialog} textarea[aria-label="Section 1: queries, one per line"]`, "digital twin state synchronisation");
    await shot(page, WEB, "new-draft-outline-desktop", dialog);
    await size(page, NARROW, "narrow");
    await shot(page, WEB, "new-draft-outline-narrow", dialog);
    await size(page, DESKTOP, "wide");
    await page.locator(`${dialog} button::-p-text(Create draft)`).click();
    await confirmWrite(page);
    await page.waitForSelector("[data-prep-strip]");
    await shot(page, WEB, "draft-strip-desktop", "[data-prep-strip]", 0);
  });
});
