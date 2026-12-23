import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";

const PAPER = '[data-pane="paper"]';
const AGENT = '[data-pane="agent"]';
const SAID = "[data-ask-said]";
const OVERVIEW = "sample_dt_overview_2024";
const KEYS = [OVERVIEW, "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];

async function openMarked(page: Page): Promise<void> {
  await page.evaluate((citekey) => (location.hash = `#/paper/${citekey}?mark=synchronisation+asset`), OVERVIEW);
  await page.waitForSelector(`${PAPER} [data-match-count]`);
}

function currentPassage(page: Page): Promise<string | null> {
  return page.$eval(PAPER, (pane) => pane.querySelector('mark[aria-current="true"]')?.closest("[data-index]")?.getAttribute("data-index") ?? null);
}

describe("marks and stepping in a paper opened from a query, on the sample project's papers", () => {
  let app: App;
  let page: Page;
  let total = 0;

  beforeAll(async () => {
    app = await launch({ papers: KEYS });
    page = app.page;
    await textOf(page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it("marks and counts the query's words in the paper, and none in the Agent pane", async () => {
    await openMarked(page);
    total = Number((await page.$eval(`${PAPER} [data-match-count]`, (count) => count.textContent!)).split(" ")[0]);
    expect(total).toBe(7);
    await page.waitForSelector(`${PAPER} mark`);
    expect(await page.$$(`${AGENT} mark, ${AGENT} [data-match-count]`)).toHaveLength(0);
  });

  it("steps with F3 and Shift+F3, stopping the browser's own F3", async () => {
    await page.evaluate(() => {
      const seen = window as unknown as { kept: boolean[] };
      seen.kept = [];
      window.addEventListener("keydown", (event) => event.key === "F3" && seen.kept.push(event.defaultPrevented));
    });
    await page.keyboard.press("F3");
    expect(await textOf(page, SAID, "Match 1 of")).toBe(`Match 1 of ${total} in the paper`);
    expect(await currentPassage(page)).not.toBeNull();
    await page.keyboard.press("F3");
    expect(await textOf(page, SAID, "Match 2 of")).toBe(`Match 2 of ${total} in the paper`);
    await page.keyboard.down("Shift");
    await page.keyboard.press("F3");
    await page.keyboard.up("Shift");
    expect(await textOf(page, SAID, "Match 1 of")).toBe(`Match 1 of ${total} in the paper`);
    expect(await page.evaluate(() => (window as unknown as { kept: boolean[] }).kept)).toEqual([true, true, true]);
  });

  it("has no serious or critical axe-core violation with marks shown, in both themes and at 375px", async () => {
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 375, "narrow");
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "dark"));
    await page.reload();
    await page.waitForSelector(`${PAPER} mark`);
    await page.keyboard.press("F3");
    await page.waitForSelector(`${PAPER} mark[aria-current="true"]`);
    expect(await seriousViolations(page)).toEqual([]);
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "light"));
  });

  it("clears the marks on Esc and stays in the paper", async () => {
    await page.focus(`${PAPER} article[data-passage]`);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("mark, [data-match-count]"));
    expect(await page.evaluate(() => location.hash)).toContain(`/paper/${OVERVIEW}`);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
