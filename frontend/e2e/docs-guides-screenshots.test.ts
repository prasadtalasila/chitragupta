import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { waitUntilTheTextIsDrawnAndNoCheckIsRunning } from "./cards-level";
import { clearConsole, clickText, confirmWrite, foldConsole, go, launchSample, logged, openWide, READ, shot, SHOTS, size, SLOW, TOOLBAR, WEB } from "./docs-shots";
import { type App, textOf } from "./harness";
import { clickTool } from "./page-checks";

const GUIDE = { width: 1360, height: 820, deviceScaleFactor: 1.4 };
const DRAFT = "#/drafts/dt-overview/staleness-chapter";
const CHAPTER_FILE = join("content", "drafts", "dt-overview", "staleness-chapter.md");
const SYNC_PAGE = "[data-job-panel]";
const SENTENCE = " You need no programming for this.";
// Each part, and where its number sits in it as shares of its width and height, clear of the words.
const PARTS: [string, number, number][] = [
  ["header", 0.62, 1], ['[data-pane="rail"]', 0.85, 0.64], [`${READ} h2`, 0.6, 0.5], ["[data-read-side] [data-cards-strip]", 0.5, 0.85],
  ["[data-console]", 0.5, 0.75], ['[data-pane="agent"]', 0.5, 0.5], ["[data-status-bar]", 0.5, 0.5],
];

async function numberTheParts(page: Page): Promise<void> {
  await page.evaluate((parts) => {
    parts.forEach(([selector, across, down], index) => {
      const part = document.querySelector(selector);
      if (!part) throw new Error(`nothing matches ${selector}`);
      const box = part.getBoundingClientRect();
      const badge = document.createElement("div");
      badge.dataset.badge = "";
      badge.textContent = String(index + 1);
      Object.assign(badge.style, {
        position: "fixed", zIndex: "9999", width: "30px", height: "30px", borderRadius: "15px", background: "#b91c1c", color: "#fff",
        font: "700 17px/30px sans-serif", textAlign: "center", boxShadow: "0 0 0 3px #fff",
        left: `${box.left + box.width * across - 15}px`, top: `${box.top + box.height * down - 15}px`,
      });
      document.body.append(badge);
    });
  }, PARTS);
}

describe.skipIf(!SHOTS)("the tutorial's steps and the User interface page's screenshots, on a fresh copy of the sample project", () => {
  let app: App;
  let page: Page;
  const chapter = () => readFileSync(join(app.project, CHAPTER_FILE), "utf8");
  let before: string;

  beforeAll(async () => {
    app = await launchSample({});
    page = app.page;
    await openWide(app);
    await size(page, GUIDE, "wide");
  }, SLOW);

  afterAll(() => app?.close());

  it("reads the five papers in from the status bar", { timeout: SLOW }, async () => {
    await clickText(page, "[data-status-bar]", "Sync");
    await textOf(page, SYNC_PAGE, "Re-parse every PDF");
    await clickText(page, SYNC_PAGE, "Start sync");
    await textOf(page, SYNC_PAGE, "Parsed 5, skipped 0, failed 0, no PDF 0, stale 0.");
    await textOf(page, "[data-status-bar]", "Last sync at");
    await clearConsole(page);
  });

  it("finds three papers for the tutorial's query", { timeout: SLOW }, async () => {
    await go(page, "#/corpus/query", '[data-query-page] input:not([type="checkbox"])');
    await page.type('[data-query-page] input:not([type="checkbox"])', "stale data operator trust");
    await page.keyboard.press("Enter");
    await logged(page, "3 papers, 6 passages");
    await shot(page, WEB, "tutorial-query-desktop");
  });

  it("passes the gate, and shows the draft with its parts numbered", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, DRAFT, `${READ} [data-citekey]`);
    await clickTool(page, "gate");
    await logged(page, "Ok: true, Citations: 4");
    await numberTheParts(page);
    await shot(page, WEB, "ui-layout-desktop");
    await page.evaluate(() => document.querySelectorAll("[data-badge]").forEach((badge) => badge.remove()));
  });

  it("opens the cited paper at its page, and goes back with Esc", { timeout: SLOW }, async () => {
    const citekey = `${READ} [data-citekey="sample_dt_factory_2022"]`;
    await page.hover(citekey);
    await textOf(page, "body", "p. 2: a whole page, not a passage");
    await page.locator("[data-cite-preview] button::-p-text(Open paper)").click();
    await textOf(page, '[role="dialog"]', "matched page");
    await shot(page, WEB, "tutorial-source-desktop");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
  });

  it("snapshots, then edits line 8 and saves through the gate", { timeout: SLOW }, async () => {
    before = chapter();
    await go(page, `${DRAFT}?step=versions`, "[data-versions-snapshot]");
    await page.click("[data-versions-snapshot]");
    await page.waitForSelector('[data-confirm-write] input[name="label"]');
    await page.type('[data-confirm-write] input[name="label"]', "before my edit");
    await confirmWrite(page);
    await logged(page, "Label: before my edit");
    await clearConsole(page);
    await go(page, `${DRAFT}?step=content`, `${TOOLBAR} [data-mode="edit"]`);
    await page.click(`${TOOLBAR} [data-mode="edit"]`);
    await page.waitForSelector("[data-edit-side] .cm-content");
    await page.click("[data-edit-side] .cm-line:nth-child(8)");
    await page.keyboard.press("End");
    await page.keyboard.press("End");
    await page.keyboard.type(SENTENCE);
    await textOf(page, "[data-edit-side]", "Unsaved changes");
    await clickText(page, "[data-edit-side]", "Save");
    await textOf(page, "[data-edit-side]", "Saved on disk");
    await textOf(page, "[data-result-line]", "All 4 citations are in your corpus.");
    expect(chapter()).toContain(`no value at all.${SENTENCE}`);
    await page.waitForSelector('[data-edit-side] [data-status-dot="Reader"]', { timeout: SLOW });
    await waitUntilTheTextIsDrawnAndNoCheckIsRunning(page, "[data-edit-side]");
    await shot(page, WEB, "tutorial-edit-desktop", "[data-pane]:has([data-edit-side])");
  });

  it("rolls back to the snapshot, leaving the chapter as it was", { timeout: SLOW }, async () => {
    await go(page, `${DRAFT}?step=versions`, "[data-versions] [data-version]");
    await page.$$eval("[data-versions] tr", (rows) => {
      const row = rows.find((found) => found.textContent?.includes("before my edit"))!;
      [...row.querySelectorAll("button")].find((button) => button.textContent?.includes("Roll back"))!.click();
    });
    await confirmWrite(page);
    await page.waitForSelector("[data-versions] [data-version][data-new]");
    expect(chapter()).toBe(before);
  });

  it("the draft with both side panes hidden", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await foldConsole(page);
    await go(page, `${DRAFT}?step=content&mode=read`, `${READ} h1`);
    for (const digit of ["8", "9"]) {
      await page.keyboard.down("Control");
      await page.keyboard.down("Shift");
      await page.keyboard.press(`Digit${digit}` as "Digit8");
      await page.keyboard.up("Shift");
      await page.keyboard.up("Control");
    }
    await shot(page, WEB, "ui-hidden-panes-desktop");
  });
});
