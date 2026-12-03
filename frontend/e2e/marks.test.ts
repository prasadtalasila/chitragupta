import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";

const CORPUS = '[data-pane="corpus"]';
const PAPER = '[data-pane="paper"]';
const AGENT = '[data-pane="agent"]';
const ROWS = `${CORPUS} [role="option"]`;
const BOX = "[data-search-box]";
const PROMPT = "#agent-prompt";
const SAID = "[data-search-said]";
const OVERVIEW = "sample_dt_overview_2024";
const KEYS = [OVERVIEW, "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const REPLY = "Synchronisation keeps the twin close to its asset.";
const WORDS = "synchronisation asset";

async function openOverview(page: Page): Promise<void> {
  await page.waitForFunction((rows, key) => [...document.querySelectorAll(rows)].some((row) => row.textContent?.includes(key)), {}, ROWS, OVERVIEW);
  await page.$$eval(ROWS, (rows, key) => (rows.find((row) => row.textContent?.includes(key)) as HTMLElement).click(), OVERVIEW);
  await page.waitForSelector(`${PAPER} article[data-passage]`);
}

async function replied(page: Page): Promise<void> {
  await page.focus(PROMPT);
  await page.$eval(PROMPT, (box, text) => {
    (box as HTMLTextAreaElement).value = text;
    box.dispatchEvent(new Event("input"));
  }, JSON.stringify([{ text: REPLY, chunks: 5, delay: 0.05 }]));
  await page.keyboard.down("Control");
  await page.keyboard.press("Enter");
  await page.keyboard.up("Control");
  await textOf(page, `${AGENT} [data-item="text"]`, REPLY);
}

async function searchFor(page: Page, query: string): Promise<void> {
  await page.focus(BOX);
  await page.keyboard.type(query);
  await textOf(page, `${CORPUS} [data-corpus-count]`, "match");
  await page.waitForSelector(`${AGENT} [data-match-count]`);
}

function countOf(page: Page, pane: string): Promise<string> {
  return page.$eval(`${pane} [data-match-count]`, (count) => count.textContent ?? "");
}

function marksIn(page: Page, pane: string): Promise<number> {
  return page.$$eval(`${pane} mark`, (marks) => marks.length);
}

function currentPassage(page: Page): Promise<string | null> {
  return page.$eval(PAPER, (pane) => pane.querySelector('mark[aria-current="true"]')?.closest("[data-index]")?.getAttribute("data-index") ?? null);
}


// Quick-find's popup takes the first Esc while it is open, before the search's own steps.
async function closeQuickFind(page: Page): Promise<void> {
  if (!(await page.$("#quick-find"))) return;
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("#quick-find"));
}

describe("marks, counts and stepping, on the sample project's papers", () => {
  let app: App;
  let page: Page;
  let paperMarks = 0;

  beforeAll(async () => {
    app = await launch({ papers: KEYS });
    page = app.page;
    await textOf(page, "header", "Connected");
    await openOverview(page);
    await replied(page);
  });

  afterAll(() => app?.close());

  it("marks the open paper and the streamed reply, and counts every pane at 1440px", async () => {
    await searchFor(page, WORDS);
    paperMarks = Number((await countOf(page, PAPER)).split(" ")[0]);
    expect(paperMarks).toBe(7);
    expect(await countOf(page, AGENT)).toBe("4 matches");
    expect(await marksIn(page, AGENT)).toBe(4);
    expect(await marksIn(page, PAPER)).toBeGreaterThan(0);
    expect(await marksIn(page, CORPUS)).toBeGreaterThan(0);
    expect(await textOf(page, SAID, "in the conversation")).toBe("1 paper matches. 7 matches in the paper. 4 matches in the conversation.");
  });

  it("steps through the Paper's marks with F3 and Enter in the box, stopping the browser's own F3", async () => {
    await page.evaluate(() => {
      const seen = window as unknown as { kept: boolean[] };
      seen.kept = [];
      window.addEventListener("keydown", (event) => event.key === "F3" && seen.kept.push(event.defaultPrevented));
    });
    await page.click(`${PAPER} article[data-passage]`);
    await page.focus(BOX);
    await page.keyboard.press("F3");
    expect(await textOf(page, SAID, "Match 1 of")).toBe(`Match 1 of ${paperMarks} in the paper`);
    expect(await currentPassage(page)).not.toBeNull();
    await page.keyboard.press("Enter");
    expect(await textOf(page, SAID, "Match 2 of")).toBe(`Match 2 of ${paperMarks} in the paper`);
    await page.keyboard.down("Shift");
    await page.keyboard.press("F3");
    await page.keyboard.up("Shift");
    expect(await textOf(page, SAID, "Match 1 of")).toBe(`Match 1 of ${paperMarks} in the paper`);
    expect(await page.evaluate((box) => document.activeElement?.matches(box), BOX)).toBe(true);
    expect(await page.evaluate(() => (window as unknown as { kept: boolean[] }).kept)).toEqual([true, true]);
  });

  it("has no serious or critical axe-core violation with a search active in the light theme", async () => {
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("puts the counts on the three tabs at 375px", async () => {
    await atWidth(page, 375, "narrow");
    await page.waitForFunction(() => document.querySelectorAll('[role="tab"] [data-count-badge]').length === 3);
    const names = await page.$$eval('[role="tab"]', (tabs) => tabs.map((tab) => tab.querySelector(".sr-only")?.textContent ?? ""));
    expect(names).toEqual([", 1 paper matches", `, ${paperMarks} matches`, ", 4 matches"]);
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
  });

  it("removes every mark and count on Esc", async () => {
    await page.focus(BOX);
    await closeQuickFind(page);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("mark, [data-match-count], [data-count-badge]"));
    expect(await page.$eval(BOX, (box) => (box as HTMLInputElement).value)).toBe("");
  });

  it("has no serious or critical axe-core violation with a search active in the dark theme", async () => {
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "dark"));
    await page.reload();
    await textOf(page, "header", "Connected");
    await page.waitForSelector(`${PAPER} article[data-passage]`);
    await textOf(page, `${AGENT} [data-item="text"]`, REPLY);
    await page.click(`${PAPER} article[data-passage]`);
    await searchFor(page, WORDS);
    await page.keyboard.press("F3");
    await page.waitForSelector(`${PAPER} mark[aria-current="true"]`);
    expect(await seriousViolations(page)).toEqual([]);
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "light"));
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
