import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { smallTargets } from "./reads";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const MENU = "[data-corpus-menu]";
const VIEW = '[data-pane="view"]';
const ICONS = 'nav[aria-label="Corpus, icons"]';

const READY: readonly (readonly [string, string, string, string])[] = [
  ["ledger", "ledger", "All papers", '[data-results-grid] [role="row"][data-citekey]'],
  ["search", "search", "Find", 'input[aria-label="Find papers"]'],
  ["topics-table", "topics", "Topics", "[data-topic-row]"],
  ["topics-graph", "topics", "Topics", "[data-topic-canvas] canvas"],
  ["topics-path", "topics", "Topics", "[data-topic-search]"],
  ["topics-disagreements", "disagreements", "Disagreements", "[data-answer-card]"],
  ["citations-table", "citations", "Citations", "[data-citations-view]"],
  ["citations-graph", "citations", "Citations", "[data-citations-view]"],
  ["tokens", "tokens", "Tokens", "[data-tokens-empty]"],
  ["sync", "sync", "Sync and enrich", "[data-sync-form]"],
  ["discover", "discover", "Discover", '[data-run="POST /api/corpus/discover/out"]'],
  ["doctor", "doctor", "Doctor", '[data-run-form][data-for="GET /api/doctor"]'],
];

async function visit(page: Page, hash: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(`[data-screen="corpus"] ${VIEW} [data-screen-heading]`);
}

async function logged(page: Page, said: string): Promise<void> {
  await page.waitForFunction((words) => document.querySelector('[role="log"]')?.textContent?.includes(words), { timeout: 60_000 }, said);
}

async function clickText(page: Page, scope: string, words: string): Promise<void> {
  await page.$$eval(
    `${scope} button`,
    (buttons, wanted) => (buttons.find((found) => found.textContent?.trim() === wanted) as HTMLButtonElement).click(),
    words,
  );
}

describe("the corpus screen, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("goes through every view from the menu, marking the open one", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, "#/corpus/search");
    expect(await page.$eval(MENU, (menu) => menu.tagName)).toBe("NAV");
    for (const [id, entry, heading, ready] of READY) {
      if (id.endsWith("-graph") || id.endsWith("-path")) await visit(page, `#/corpus/${id.replace("-", "/")}`);
      else await page.click(`${MENU} [data-view-id="${entry}"]`);
      await page.waitForSelector(`${VIEW} ${ready}`);
      await page.waitForFunction((title) => document.querySelector(`[data-pane="view"] [data-screen-heading]`)?.textContent === title, {}, heading);
      expect(await page.$$eval(`${MENU} [aria-current="page"]`, (found) => found.map((link) => link.getAttribute("data-view-id")))).toEqual([entry]);
    }
    expect(await page.$eval(MENU, (menu) => menu.textContent ?? "")).not.toContain("Registry");
  });

  it("sends #/commands/doctor to Project › Doctor, which prints the toolchain's check in the console", async () => {
    await page.evaluate(() => (location.hash = "#/commands/doctor"));
    await page.waitForFunction(() => location.hash === "#/corpus/doctor");
    await page.waitForSelector(`${VIEW} [data-run-form]`);
    await clickText(page, `${VIEW} [data-run-form]`, "Check the toolchain");
    await logged(page, "chitragupta doctor");
  });

  it("sends any other #/commands link home", async () => {
    await page.evaluate(() => (location.hash = "#/commands/review/coverage"));
    await page.waitForFunction(() => location.hash === "#/");
    await page.waitForSelector('[data-screen="landing"] [data-screen-heading]');
  });

  it("starts a sync from Maintain › Sync and enrich, its options in words, and shows its result there", async () => {
    await visit(page, "#/corpus/sync");
    expect(await page.$eval(`${VIEW} [data-sync-form]`, (form) => form.textContent ?? "")).toContain("Re-parse every PDF");
    expect(await page.$eval(VIEW, (view) => view.textContent ?? "")).not.toContain("--");
    await clickText(page, `${VIEW} [data-sync-form]`, "Start sync");
    await page.waitForSelector(`${VIEW} [data-job-result]`, { timeout: 60_000 });
    expect(await page.$eval(`${VIEW} [data-job-result]`, (result) => result.textContent ?? "")).toContain("Parsed");
    await logged(page, "chitragupta corpus sync");
  });

  it("opens one group's views from its icon at 1024px", async () => {
    await atWidth(page, 1024, "medium");
    await visit(page, "#/corpus/search");
    await page.locator(`${ICONS} button[aria-label="Topics"]`).click();
    await page.waitForSelector(`[role="dialog"] ${MENU}`);
    expect(await page.$$eval(`[role="dialog"] ${MENU} [data-group] h3`, (found) => found.map((heading) => heading.textContent))).toEqual(["Topics"]);
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`[role="dialog"] ${MENU} [data-view-id="topics"]`);
    await page.waitForFunction(() => location.hash === "#/corpus/topics/path" && !document.querySelector('[role="dialog"]'));
    await atWidth(page, 1440, "wide");
  });

  it("opens the folded menu whole at 1440px, from its arrow, an icon or its handle, and has no axe-core violation folded", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, "#/corpus/search");
    const groups = () => page.$$eval(`${MENU} [data-group] h3`, (found) => found.filter((heading) => heading.checkVisibility()).map((heading) => heading.textContent));
    const all = ["Papers", "Topics", "Citations", "Maintain", "Project"];
    const fold = async () => {
      await page.locator('button[aria-label="Hide the corpus menu"]').click();
      await page.waitForSelector(ICONS);
      expect(await groups()).toEqual([]);
    };
    const opened = async () => {
      await page.waitForFunction((icons, menu) => !document.querySelector(icons) && document.querySelector(menu)?.checkVisibility(), {}, ICONS, MENU);
      expect(await groups()).toEqual(all);
    };
    await fold();
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator(`${ICONS} button[aria-label="Show the corpus menu"]`).click();
    await opened();
    await fold();
    await page.locator(`${ICONS} button[aria-label="Citations"]`).click();
    await opened();
    expect(await page.evaluate(() => document.activeElement?.getAttribute("data-view-id"))).toBe("citations");
    await fold();
    await page.focus('[data-pane-handle="menu"], [role="separator"]');
    await page.keyboard.press("Enter");
    await opened();
  });

  it("opens a view in its own tab below 900px, and the menu in the Corpus tab, on 44px targets", async () => {
    await atWidth(page, 390, "narrow");
    await visit(page, "#/corpus/search");
    expect(await page.$$eval('[aria-label="Screens"] [role="tab"]', (found) => found.map((tab) => tab.textContent?.trim()))).toEqual(["Corpus", "View", "Agent"]);
    await page.locator('[aria-label="Screens"] [role="tab"]::-p-text(Corpus)').click();
    await page.waitForFunction(() => location.hash.includes("pane=corpus"));
    await page.waitForSelector(`${MENU} [data-view-id="doctor"]`, { visible: true });
    expect(await smallTargets(page)).toEqual([]);
    expect(await page.$$eval(`${MENU} a`, (links) => links.filter((link) => link.getBoundingClientRect().height < 44).length)).toBe(0);
    await page.click(`${MENU} [data-view-id="doctor"]`);
    await page.waitForFunction(() => location.hash === "#/corpus/doctor");
    await page.waitForSelector(`${VIEW} [data-run-form]`, { visible: true });
    for (const [hash, count] of [["#/corpus/topics/table", 3], ["#/corpus/citations/table", 2]] as const) {
      await visit(page, hash);
      await page.waitForFunction((want) => document.querySelectorAll('nav[aria-label="View"] a').length === want, {}, count);
      expect(await page.$$eval('nav[aria-label="View"] a', (links) => links.filter((link) => link.getBoundingClientRect().height < 44).length)).toBe(0);
    }
    await atWidth(page, 1440, "wide");
  });

  it.each([
    ["search", "[data-results-grid]"],
    ["ledger", "[data-results-grid]"],
    ["sync", "[data-job-result]"],
    ["doctor", "[data-run-form]"],
    ["tokens", "[data-tokens-empty]"],
  ])("has no serious axe-core violation on %s, in both themes at 1440, 1024 and 375px, and no horizontal scroll", async (id, ready) => {
    await atWidth(page, 1440, "wide");
    await visit(page, `#/corpus/${id}`);
    await page.waitForSelector(`${VIEW} ${ready}`);
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      for (const theme of ["light", "dark"]) {
        await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
        expect(await seriousViolations(page)).toEqual([]);
      }
      expect(await hasHorizontalScroll(page)).toBe(false);
    }
    await page.evaluate(() => (document.documentElement.dataset.theme = "light"));
    await atWidth(page, 1440, "wide");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
