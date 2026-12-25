import type { HTTPRequest, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const PAGE = "[data-job-panel]";
const DIALOG = '[role="dialog"][data-state="open"]';
const ANY_DIALOG = '[role="dialog"]';
const LINE = "[data-status-bar] [data-job-line]";
// Five papers at eight seconds each over two workers, with room for a slow runner.
const SYNCING = 60_000;

async function lineIs(page: Page, pattern: string): Promise<void> {
  try {
    await page.waitForFunction((where, wanted) => new RegExp(wanted).test(document.querySelector(where)?.textContent ?? ""), { timeout: SYNCING }, LINE, pattern);
  } catch (error) {
    const shown = await page.evaluate((where) => document.querySelector(where)?.textContent ?? "nothing", "[data-status-bar]");
    throw new Error(`the status bar said "${shown}", not /${pattern}/`, { cause: error });
  }
}

async function clickText(page: Page, scope: string, words: string): Promise<void> {
  await page.$$eval(
    `${scope} button`,
    (buttons, wanted) => (buttons.find((found) => found.textContent?.trim() === wanted) as HTMLButtonElement).click(),
    words,
  );
}

// The server's own record of what it started, read with the page's token.
function currentCommand(page: Page): Promise<string | null> {
  return page.evaluate(async () => {
    const headers = { Authorization: `Bearer ${sessionStorage.getItem("chitragupta.token")}` };
    const { job } = await (await fetch("/api/jobs/current", { headers })).json();
    return job === null ? null : (job.command ?? "");
  });
}

// The page keeps its options while it stays open.
async function tickReparse(page: Page): Promise<void> {
  await page.locator(`${PAGE} input[name="reparse"]`).wait();
  await page.$eval(`${PAGE} input[name="reparse"]`, (box) => (box as HTMLInputElement).checked || (box as HTMLInputElement).click());
}

async function confirmReparse(page: Page): Promise<void> {
  await atWidth(page, 1440, "wide");
  await openPage(page);
  await tickReparse(page);
  await clickText(page, "[data-sync-form]", "Start sync");
  await page.waitForSelector(`${DIALOG} [data-confirm-option="reparse"]`);
  await clickText(page, DIALOG, "Confirm and start");
  const started = `${PAGE} [data-job-progress] [data-job-started]`;
  await page.waitForSelector(started);
  await page.waitForFunction((where) => document.querySelector(where)?.textContent !== "Starting…", {}, started);
}

// The running job's words on the landing, then the explorer at both widths, then after a reload.
async function followed(page: Page): Promise<void> {
  await lineIs(page, "^Syncing \\d of 5$");
  await page.evaluate(() => (window.location.hash = "#/corpus/search"));
  await lineIs(page, "^Syncing \\d of 5$");
  await atWidth(page, 375, "narrow");
  await lineIs(page, "^Sync \\d/5$");
  await atWidth(page, 1440, "wide");
  await page.reload();
  await lineIs(page, "^Syncing \\d of 5$");
}

async function openPage(page: Page): Promise<void> {
  await page.locator('[data-status-bar] [data-action="sync"]').click();
  await page.waitForSelector(`${PAGE} [data-sync-form]`);
}

describe("sync from the status bar, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  const posts: string[] = [];

  beforeAll(async () => {
    // Two parse workers, so the run reports a progress line per document as the pool finishes it.
    process.env.PARSER_WORKERS = "2";
    app = await launch({ sample: true, papers: PAPERS, start: "", slow: 8 });
    page = app.page;
    page.on("request", (request: HTTPRequest) => {
      if (request.method() === "POST" && request.url().endsWith("/api/corpus/sync")) posts.push(request.url());
    });
    await page.waitForSelector('[data-status-bar] [data-action="sync"]');
  });

  afterAll(async () => {
    delete process.env.PARSER_WORKERS;
    await app?.close();
  });

  it.each([
    [375, "narrow"],
    [1440, "wide"],
  ])("asks before a re-parse at %ipx, and Cancel and Escape send nothing", async (width, tier) => {
    await atWidth(page, width, tier);
    await openPage(page);
    await tickReparse(page);
    for (const leave of ["Cancel", "Escape"]) {
      await clickText(page, "[data-sync-form]", "Start sync");
      await page.waitForSelector(`${DIALOG} [data-confirm-option="reparse"]`);
      expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-cancel"))).toBe(true);
      expect(await seriousViolations(page)).toEqual([]);
      if (leave === "Escape") await page.keyboard.press("Escape");
      else await clickText(page, DIALOG, "Cancel");
      await page.waitForFunction((where) => !document.querySelector(where), {}, ANY_DIALOG);
    }
    expect(posts).toEqual([]);
    expect(await currentCommand(page)).toBeNull();
  });

  it("re-parses for real, shows progress on every screen and width, survives a reload, and refreshes the reads", async () => {
    await confirmReparse(page);
    expect(posts).toHaveLength(1);
    expect(await currentCommand(page)).toBe("python -m chitragupta.corpus sync --reparse --json");
    expect(await page.$eval(`${PAGE} [data-job-options]`, (options) => (options as HTMLFieldSetElement).disabled)).toBe(true);
    await page.evaluate(() => (window.location.hash = "#/"));
    await followed(page);
    const ledgerReads = await page.evaluate(() => performance.getEntriesByType("resource").filter((entry) => entry.name.includes("/api/corpus/ledger")).length);
    await page.waitForFunction((where) => /^Last sync at \d/.test(document.querySelector(where)?.textContent ?? ""), { timeout: SYNCING }, "[data-status-bar] [data-last-sync]");
    expect(await page.$(LINE)).toBeNull();
    await page.waitForFunction(
      (before) => performance.getEntriesByType("resource").filter((entry) => entry.name.includes("/api/corpus/ledger")).length > before,
      {},
      ledgerReads,
    );
    await openPage(page);
    await page.waitForSelector(`${PAGE} [data-job-result]`);
    expect(await page.$eval(PAGE, (found) => found.textContent ?? "")).toContain("Parsed 5, skipped 0, failed 0");
    expect(await seriousViolations(page)).toEqual([]);
    expect(posts).toHaveLength(1);
    expect(app.problems).toEqual([]);
  }, 2 * SYNCING);
});
