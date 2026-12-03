import { copyFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import {
  type App,
  atWidth,
  focusedPane,
  hasHorizontalScroll,
  launch,
  paneFocused,
  seriousViolations,
  stop,
  textOf,
  visiblePanes,
  watchedPage,
  WORKSPACE,
} from "./harness";

const CORPUS = '[data-pane="corpus"]';
const PAPER = '[data-pane="paper"]';
const ROWS = `${CORPUS} [role="option"]`;
const LISTBOX = `${CORPUS} [role="listbox"]`;
const COUNT = `${CORPUS} [data-corpus-count]`;
const OVERVIEW = "sample_dt_overview_2024";
const SYNC = "sample_dt_sync_2023";
const KEYS = [OVERVIEW, SYNC, "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];

async function rowsShown(page: Page, count: number): Promise<string[]> {
  await page.waitForFunction((where, n) => document.querySelectorAll(where).length === n, {}, ROWS, count);
  return page.$$eval(ROWS, (rows) => rows.map((row) => row.textContent?.replace(/\s+/g, " ").trim() ?? ""));
}

async function rowOf(page: Page, citekey: string): Promise<number> {
  const rows = await rowsShown(page, 5);
  return rows.findIndex((row) => row.includes(citekey));
}

async function activate(page: Page, citekey: string): Promise<void> {
  const index = await rowOf(page, citekey);
  await page.focus(LISTBOX);
  await page.keyboard.press("Home");
  for (let step = 0; step < index; step += 1) await page.keyboard.press("ArrowDown");
}

async function chooseStatus(page: Page, status: string): Promise<void> {
  await page.select(`${CORPUS} select`, status);
}

async function chooseCollection(page: Page, name: string): Promise<void> {
  await page.click(`${CORPUS} [aria-label="Show the collections"]`);
  await page.waitForSelector('[data-slot="combobox-item"]');
  for (const item of await page.$$('[data-slot="combobox-item"]')) {
    if ((await item.evaluate((node) => node.textContent?.replace(/\s+/g, " ").trim())) === name) return item.click();
  }
  throw new Error(`no collection named ${name}`);
}

async function clickButton(page: Page, within: string, name: string): Promise<void> {
  await page.waitForFunction(
    (where, text) => [...document.querySelectorAll(`${where} button`)].some((b) => b.textContent?.trim() === text),
    {},
    within,
    name,
  );
  await page.$$eval(
    `${within} button`,
    (buttons, text) => (buttons.find((b) => b.textContent?.trim() === text) as HTMLButtonElement).click(),
    name,
  );
}

async function home(page: Page, query = ""): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `${WORKSPACE}${query}`);
}

async function listShown(page: Page): Promise<void> {
  await page.waitForFunction((where) => document.querySelector(where)?.checkVisibility(), {}, LISTBOX);
}

describe("the Corpus pane, on the sample project's papers", () => {
  let app: App;
  let page: Page;
  let ledger: string;

  beforeAll(async () => {
    app = await launch({ papers: KEYS });
    page = app.page;
    ledger = join(app.project, "content", "ledger.sqlite");
    await textOf(page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it("lists the five papers with their titles, keys and statuses, and counts them", async () => {
    const rows = await rowsShown(page, 5);
    expect(rows.find((row) => row.includes(OVERVIEW))).toContain("Digital Twins: Definitions, Distinctions, and a Short Taxonomy");
    expect(rows.find((row) => row.includes("sample_std_interop_2021"))).toContain("Parse failed");
    expect(await textOf(page, COUNT, "papers")).toBe("5 papers");
  });

  it("narrows the list and its count by status and by collection, on the server", async () => {
    await chooseStatus(page, "parse_failed");
    expect(await rowsShown(page, 1)).toEqual([expect.stringContaining("sample_std_interop_2021")]);
    expect(await textOf(page, COUNT, "of")).toBe("1 of 5 papers");
    await chooseStatus(page, "");
    await rowsShown(page, 5);
    await chooseCollection(page, "Digital Twins / Operations 2");
    const rows = await rowsShown(page, 2);
    expect(rows.every((row) => /sample_dt_(sync_2023|factory_2022)/.test(row))).toBe(true);
    expect(await textOf(page, COUNT, "of")).toBe("2 of 5 papers");
  });

  it("says a filter left nothing, and Clear filters restores every row", async () => {
    await chooseStatus(page, "parse_failed");
    expect(await textOf(page, `${CORPUS} [role="status"]`, "No paper")).toContain("No paper in this collection.");
    await clickButton(page, CORPUS, "Clear filters");
    await rowsShown(page, 5);
  });

  it("opens the active row's paper with Enter, and moving the active row opens nothing", async () => {
    await page.focus(LISTBOX);
    await page.keyboard.press("End");
    await activate(page, OVERVIEW);
    expect(await page.evaluate(() => location.hash)).toBe(WORKSPACE);
    await page.keyboard.press("Enter");
    expect(await textOf(page, PAPER, "docling · 4 passages")).toContain(OVERVIEW);
    expect(await focusedPane(page)).toBe("corpus");
    expect(await page.$eval(`${ROWS}[aria-current="true"]`, (row) => row.textContent)).toContain(OVERVIEW);
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation on the list in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await atWidth(page, 1440, "wide");
    await rowsShown(page, 5);
    await page.waitForSelector(`${PAPER} article[data-passage]`);
    await page.focus(LISTBOX);
    await page.keyboard.press("ArrowDown");
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("closes the drawer and focuses the reader when a paper opens at 1024px", async () => {
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "light"));
    await page.reload();
    await atWidth(page, 1024, "medium");
    await home(page);
    await clickButton(page, PAPER, "Corpus");
    await listShown(page);
    await rowsShown(page, 5);
    const rows = await page.$$(ROWS);
    await rows[await rowOf(page, SYNC)]?.click();
    await paneFocused(page, "paper");
    expect(await visiblePanes(page)).not.toContain("corpus");
    await page.waitForSelector(`${PAPER} article[data-passage]`);
    expect(await textOf(page, PAPER, SYNC)).toContain("docling");
  });

  it("makes the Paper tab active when a paper opens at 375px, with no sideways scroll", async () => {
    await atWidth(page, 375, "narrow");
    await home(page, "?pane=corpus");
    await listShown(page);
    await rowsShown(page, 5);
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    await activate(page, OVERVIEW);
    await page.keyboard.press("Enter");
    await paneFocused(page, "paper");
    expect(await page.evaluate(() => location.hash)).toBe(`${WORKSPACE}/${OVERVIEW}?pane=paper`);
    expect(await visiblePanes(page)).toEqual(["paper"]);
    await atWidth(page, 1440, "wide");
    await home(page);
  });

  it("says it is loading while the server's answer is held", async () => {
    const held = await watchedPage(app.browser, app.problems, app.expected);
    await held.evaluateOnNewDocument(() => {
      const real = window.fetch.bind(window);
      const waiting: (() => void)[] = [];
      let holding = true;
      (window as unknown as { release: () => void }).release = () => {
        holding = false;
        for (const go of waiting.splice(0)) go();
      };
      window.fetch = (input, init) => {
        if (!holding || !String(input).startsWith("/api/corpus/ledger")) return real(input, init);
        return new Promise((done) => waiting.push(() => done(real(input, init))));
      };
    });
    await held.setViewport({ width: 1440, height: 900 });
    await held.goto(app.url);
    await held.waitForSelector("[data-screen-heading]");
    await held.evaluate((hash) => (location.hash = hash), WORKSPACE);
    expect(await textOf(held, CORPUS, "Loading the corpus…")).toContain("Loading the corpus…");
    expect(await held.$(`${CORPUS} [aria-busy="true"]`)).not.toBeNull();
    await held.evaluate(() => (window as unknown as { release: () => void }).release());
    await rowsShown(held, 5);
    await held.browserContext().close();
  });

  it("shows the core's words for a ledger it cannot read, and Try again lists it once restored", async () => {
    app.expected.push("503 /api/corpus/ledger");
    copyFileSync(ledger, `${ledger}.kept`);
    writeFileSync(ledger, "this is not a database");
    await page.reload();
    expect(await textOf(page, `${CORPUS} [role="status"]`, "ledger.sqlite")).toContain("ledger.sqlite");
    renameSync(`${ledger}.kept`, ledger);
    await clickButton(page, CORPUS, "Try again");
    await rowsShown(page, 5);
  });

  it("shows the core's words when there is no ledger", async () => {
    renameSync(ledger, `${ledger}.kept`);
    await page.reload();
    expect(await textOf(page, `${CORPUS} [role="status"]`, "No ledger")).toContain("corpus sync");
    expect(await page.$(LISTBOX)).toBeNull();
    renameSync(`${ledger}.kept`, ledger);
    await page.reload();
    await rowsShown(page, 5);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });

  it("keeps the list it loaded when the server stops, and says so", async () => {
    await textOf(page, "header", "Connected");
    await stop(app.server);
    expect(await textOf(page, CORPUS, "loaded earlier")).toContain("The server is not answering; this list was loaded earlier.");
    expect(await page.$$(ROWS)).toHaveLength(5);
  });
});
