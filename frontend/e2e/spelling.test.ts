import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations } from "./harness";
import { clickOnCard, openCard } from "./style-cards";
import { PAPERS, SURVEY } from "./style-kit";

const CONTENT = "[data-edit-side] .cm-content";
const UNDERLINE = `${CONTENT} .cm-style-warning`;
const CARD = "[data-style-card]";

const underlined = (page: Page, word: string) =>
  page.waitForFunction((where, wanted) => [...document.querySelectorAll(where)].some((each) => each.textContent === wanted), { timeout: 60_000 }, UNDERLINE, word);

describe("spelling in the editor on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("underlines a misspelt word as it is typed, and corrects it without a save", async () => {
    const before = readFileSync(join(app.project, SURVEY), "utf8");
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?step=content"));
    await page.locator('[role="toolbar"] [data-mode="edit"]').click();
    await page.waitForSelector(`${CONTENT}[spellcheck="false"]`, { timeout: 60_000 });
    await page.click(CONTENT);
    await page.keyboard.down("Control");
    await page.keyboard.press("Home");
    await page.keyboard.up("Control");
    await page.keyboard.type("We recieve the data.\n\n");
    await underlined(page, "recieve");
    await openCard(page, "Spelling");
    // Open by itself, alone on its line, so nothing was asked for yet.
    await clickOnCard(page, "Spelling", "Suggest corrections");
    await page.waitForFunction((where) => [...document.querySelectorAll(`${where} button`)].some((each) => each.textContent?.trim() === "receive"), {}, CARD);
    expect(await seriousViolations(page)).toEqual([]);
    await clickOnCard(page, "Spelling", "receive");
    await page.waitForFunction((where) => document.querySelector(where)?.textContent?.includes("We receive the data."), {}, CONTENT);
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toBe(before);
    expect(app.problems).toEqual([]);
  });
});
