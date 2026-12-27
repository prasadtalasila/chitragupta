import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";

const PAGE = "[data-query-page]";
const OVERVIEW = "sample_dt_overview_2024";
const KEYS = [OVERVIEW, "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const QUERY = "digital twin asset";
const SECTION = "2. Keeping the twin true";

function press(page: Page, name: string, within = PAGE): Promise<void> {
  return page.locator(`${within} button::-p-text(${name})`).click();
}

function saidIn(page: Page, selector: string, words: string): Promise<string> {
  return textOf(page, `${PAGE} ${selector}`, words);
}

describe("the Query page, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  const queries = () => {
    const folder = join(app.project, "content", "queries");
    return existsSync(folder) ? readdirSync(folder) : [];
  };

  beforeAll(async () => {
    app = await launch({ sample: true, papers: KEYS, start: "" });
    page = app.page;
    await textOf(page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it("shows the whole Corpus menu at 1440 by 900 with the console open", async () => {
    await page.evaluate(() => (location.hash = "#/corpus/query"));
    await page.waitForSelector(`${PAGE} [data-query-box]`);
    await page.waitForFunction(() => document.querySelector('[data-pane="menu"] [data-pane-body]')!.clientHeight > 0);
    const [needed, shown] = await page.$eval('[data-pane="menu"] [data-pane-body]', (body) => [body.scrollHeight, body.clientHeight]);
    expect(needed).toBeLessThanOrEqual(shown!);
  });

  it("says why semantic search is off", async () => {
    await saidIn(page, "#query-semantic-off", "Semantic search");
    expect(await page.$eval(`${PAGE} [role="switch"]`, (toggle) => (toggle as HTMLButtonElement).disabled)).toBe(true);
  });

  it("answers a query typed and entered, and restores it from the address", async () => {
    await page.type(`${PAGE} [data-query-box]`, QUERY);
    await page.keyboard.press("Enter");
    await page.waitForSelector(`${PAGE} [data-citekey="${OVERVIEW}"] input[type=checkbox]`);
    await saidIn(page, "[data-query-count]", "ranked by keywords (BM25)");
    await page.waitForNetworkIdle({ idleTime: 200 });
    await page.reload();
    await page.waitForSelector(`${PAGE} [data-citekey="${OVERVIEW}"] mark`);
    await textOf(page, "header", "Connected");
  });

  it("holds a query to a collection, which a reload keeps, and gives the box a row of its own on a phone", async () => {
    const picker = `${PAGE} select[aria-label="Collection"]`;
    await page.waitForSelector(`${picker} option[value="twins"]`);
    await page.select(picker, "twins");
    await saidIn(page, "[data-query-count]", "in Digital Twins");
    await page.waitForNetworkIdle({ idleTime: 200 });
    await page.reload();
    await saidIn(page, "[data-query-count]", "in Digital Twins");
    await page.waitForSelector(`${picker} option[value="twins.operations"]`);
    expect(await page.$eval(picker, (select) => (select as HTMLSelectElement).value)).toBe("twins");
    await atWidth(page, 390, "narrow");
    const [box, select] = await page.$$eval(`${PAGE} [data-query-box], ${picker}`, (found) => found.map((each) => each.getBoundingClientRect().toJSON() as DOMRect));
    expect(box!.bottom).toBeLessThanOrEqual(select!.top);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await atWidth(page, 1440, "wide");
    await page.select(picker, "");
    await saidIn(page, "[data-query-count]", "papers · ranked");
    await textOf(page, "header", "Connected");
  });

  it("has the agent summarise the ticked passages, in one click", async () => {
    await page.click(`${PAGE} [data-citekey="${OVERVIEW}"] input[type=checkbox]`);
    await saidIn(page, "[data-query-ticked]", "1 passage ticked");
    await page.focus("#query-words");
    await page.keyboard.press("ArrowRight");
    await saidIn(page, "[data-query-length] output", "250 words");
    await press(page, "Summarise with agent");
    await saidIn(page, "[data-summary-text]", `@${OVERVIEW}`);
    await saidIn(page, "[data-query-summary]", "Written by the agent from 1 passage");
    await textOf(page, '[data-pane="agent"] [data-item="prompt"]', `Summarise 1 passage for “${QUERY}”`);
  });

  it("saves the query with its summary, and shows both after a reload", async () => {
    expect(queries()).toEqual([]);
    await press(page, "Save");
    await page.locator(`${PAGE} button::-p-text(Saved ✓)`).wait();
    const [file] = queries();
    const held = JSON.parse(readFileSync(join(app.project, "content", "queries", file!), "utf8")) as { query: string; summary: { text: string }; papers: { citekey: string }[] };
    expect(held.query).toBe(QUERY);
    expect(held.summary.text).toContain(`@${OVERVIEW}`);
    expect(held.papers.map((paper) => paper.citekey)).toContain(OVERVIEW);
    await page.waitForNetworkIdle({ idleTime: 200 });
    await page.reload();
    await saidIn(page, "[data-saved-banner]", "Saved ");
    await saidIn(page, "[data-query-summary]", "saved with this query");
    expect(queries()).toHaveLength(1);
  });

  it("sends the query and a ticked passage to a section of a draft's outline", async () => {
    await page.click(`${PAGE} [data-citekey="${OVERVIEW}"] input[type=checkbox]`);
    await press(page, "Send to section…");
    await page.waitForSelector('[data-send-dialog] select[name="draft"] option:nth-child(2)');
    await page.select('[data-send-dialog] select[name="draft"]', "content/drafts/dt-overview/survey.md");
    await page.waitForSelector('[data-send-dialog] select[name="section"]:not(:disabled)');
    await page.select('[data-send-dialog] select[name="section"]', SECTION);
    await textOf(page, "[data-send-lines]", `- ${QUERY}`);
    expect(await seriousViolations(page)).toEqual([]);
    await press(page, "Send", "[data-send-dialog]");
    await textOf(page, "[data-toast]", `Added to §2 ${SECTION}`);
    const outline = readFileSync(join(app.project, "content", "dossiers", "dt-overview", "survey", "outline.md"), "utf8");
    const section = outline.slice(outline.indexOf(`## ${SECTION}`));
    expect(section).toMatch(new RegExp(`queries:\\n- ${QUERY}\\n\\npicks:\\n- \`${OVERVIEW}\`, p\\. \\d+: `));
    expect(outline).not.toContain("Summarise");
  });

  it("lists, runs again and deletes the saved query", async () => {
    await page.locator("[data-query-tabs] a::-p-text(Saved)").click();
    await saidIn(page, "[data-saved-facts]", "Summary");
    await press(page, "Run again");
    await saidIn(page, "[data-run-again]", "The same papers as before.");
    await page.locator("[data-query-tabs] a::-p-text(Saved)").click();
    await press(page, "Delete");
    await press(page, "Delete", '[role="dialog"]');
    await saidIn(page, "[data-saved-none]", "No saved queries yet.");
    expect(queries()).toEqual([]);
  });

  it.each([
    [1440, "wide", "light"],
    [375, "narrow", "light"],
    [1440, "wide", "dark"],
    [375, "narrow", "dark"],
  ] as const)("has no serious or critical axe-core violation at %ipx (%s) in the %s theme", async (width, tier, theme) => {
    await page.evaluate((wanted) => localStorage.setItem("chitragupta.theme", wanted), theme);
    await page.evaluate((q) => (location.hash = `#/corpus/query?q=${encodeURIComponent(q)}`), QUERY);
    await page.waitForNetworkIdle({ idleTime: 200 });
    await page.reload();
    await atWidth(page, width, tier);
    await page.waitForSelector(`${PAGE} [data-citekey="${OVERVIEW}"] mark`);
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
