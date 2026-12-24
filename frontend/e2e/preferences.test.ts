import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations, textOf } from "./harness";
import { SEEDED, seedDismissals, seedSurvey, styleOnly, SURVEY, VERY } from "./preferences-seed";
import { clickOnCard } from "./style-cards";

const EDIT = "#/drafts/dt-overview/survey?mode=edit";
const KEPT = "content/style/preferences.json";
const FIXED = "content/dossiers/dt-overview/survey/style-fixed.md";
const QUESTION = '[data-preferences] [aria-label="Suggested preference"]';
const SAID = "[data-preference-said]";
const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const WAIT = { timeout: 60_000 };

async function press(page: Page, within: string, name: string): Promise<void> {
  await (await page.waitForSelector(`${within} ::-p-xpath(.//button[normalize-space(.)="${name}"])`, WAIT))!.click();
}

async function veryCards(page: Page, count: number): Promise<void> {
  const reads = (want: number) => {
    const cards = [...document.querySelectorAll("[data-style-card]")];
    const very = cards.filter((card) => card.querySelector("[data-row-toggle]")!.textContent!.includes("Very")).length;
    const underlined = [...document.querySelectorAll(".cm-style-suggestion")].some((found) => found.textContent === "very");
    return cards.length > 0 && very === want && underlined === want > 0;
  };
  await page.waitForFunction(reads, WAIT, count);
}

const flat = (page: Page, selector: string) => page.$eval(selector, (found) => found.textContent!.replace(/\s+/g, " ").trim());

describe("style preferences on a copy of the sample project's survey", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    seedSurvey(app.project);
    seedDismissals(app.project, VERY);
    await styleOnly(page);
    await page.evaluate((to) => (location.hash = to), EDIT);
    await veryCards(page, 3);
  });

  afterAll(() => app?.close());

  it("asks about a word dismissed five times over two drafts, and lists the places", async () => {
    await textOf(page, QUESTION, "Stop reporting “very”?");
    expect(await flat(page, `${QUESTION} p`)).toBe("You dismissed “very” 5 times in 2 drafts.");
    expect(existsSync(join(app.project, KEPT))).toBe(false);
    await press(page, QUESTION, "Show the 5 places");
    expect(await page.$$eval(`${QUESTION} li`, (found) => found.length)).toBe(5);
    expect(await flat(page, `${QUESTION} li p[title]`)).toBe("“Operators act on very recent readings.”");
    expect(await seriousViolations(page, "[data-cards]")).toEqual([]);
  });

  it("takes the cards and underlines away on Yes from the keyboard, leaving the draft's file alone", async () => {
    const before = readFileSync(join(app.project, SURVEY), "utf8");
    await page.focus(`${QUESTION} button`);
    await page.keyboard.press("Enter");
    await veryCards(page, 0);
    await page.waitForFunction((said) => document.activeElement?.matches(said), WAIT, SAID);
    expect(await flat(page, "[data-preferences]")).toMatch(/^“very” is no longer reported\. · Undo ?3 style findings not shown ?Preferences \(1\)$/);
    expect(JSON.parse(readFileSync(join(app.project, KEPT), "utf8")).preferences).toMatchObject([{ kind: "silence", rule: "proselint.Very", match: "very" }]);
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toBe(before);
    expect(await seriousViolations(page, "[data-cards]")).toEqual([]);
  });

  it("lists the preference after a reload, and Remove brings the findings back without asking again", async () => {
    await page.reload();
    await veryCards(page, 0);
    await textOf(page, "[data-preferences]", "3 style findings not shown");
    await page.focus("[data-open-preferences]");
    await page.keyboard.press("Enter");
    await textOf(page, "[data-preference]", "Not reported: “very”");
    expect(await seriousViolations(page, "[data-preference-list]")).toEqual([]);
    await press(page, "[data-preference]", "Remove");
    await textOf(page, "[data-preference-list]", "No preference is in force.");
    await page.waitForFunction(() => document.activeElement?.textContent === "No preference is in force.");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => document.activeElement?.hasAttribute("data-cards-filters-toggle"));
    await veryCards(page, 3);
    expect(await page.$("[data-preferences]")).toBeNull();
  });

  it("records a fix the Save carries in the dossier, by the rule's own word", async () => {
    await clickOnCard(page, "LightVerbs", "Replace with “decide”");
    await page.waitForSelector("[data-fixed]");
    expect(existsSync(join(app.project, FIXED))).toBe(false);
    await page.click("[data-editor-save]");
    await page.waitForFunction(() => document.querySelector('[aria-label="Draft editor"]')?.textContent?.includes("Saved on disk") && !document.querySelector("[data-fixed]"), WAIT);
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toContain(SEEDED.replace("make a decision", "decide"));
    const [row, ...more] = readFileSync(join(app.project, FIXED), "utf8").trim().split("\n").slice(4);
    expect(more).toEqual([]);
    expect(row).toMatch(/^\| \S+ \| chitragupta\.LightVerbs \| make a decision \| decide \| Operators act on very recent readings, and they make a decision within seconds\. \| \d{4}-\d\d-\d\d \| person \|$/);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
