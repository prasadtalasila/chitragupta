import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";

const HELD = "sample_dt_overview_2024";
const GONE = "sample_ml_anomaly_2023";
const OUTLINE = ["# Survey", "", "## 1. First", "", "brief: one", "", "picks:", `- \`${HELD}\`, p. 1: One.`, `- \`${GONE}\`, p. 2: Two.`, "", "## 2. Second", "", "brief: two", ""].join("\n");
const STEP = "#/drafts/dt-overview/survey?step=outline";

describe("an outline's folds, on a copy of the sample project", () => {
  let app: App;
  let file: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: [HELD], start: "" });
    file = join(app.project, "content", "dossiers", "dt-overview", "survey", "outline.md");
    writeFileSync(file, OUTLINE);
    await app.page.evaluate((to) => (location.hash = to), STEP);
    await app.page.waitForSelector("[data-picks-fold] strong");
  });

  afterAll(async () => {
    await app?.close();
  });

  const text = (selector: string) => app.page.$eval(selector, (found) => (found as HTMLElement).innerText.replace(/\s+/g, " ").trim());

  it("opens the picks from their count in Sections, with the missing paper's labelled", async () => {
    const { page } = app;
    expect(await text("[data-picks-fold]")).toBe("2 picks · 1 not parsed in your corpus▸");
    expect(await text("[data-outline-section]")).not.toContain("Two.");
    await page.click("[data-picks-fold]");
    await page.waitForFunction(() => document.querySelector<HTMLElement>("[data-outline-section]")!.innerText.includes("Two."));
    expect(await page.$$eval("[data-not-in-ledger]", (found) => found.length)).toBe(1);
  });

  it("opens the picks and folds a section in Read", async () => {
    const { page } = app;
    await page.click('[data-outline-view="read"]');
    await page.waitForSelector('[data-read] [data-fold="picks"] strong');
    expect(await text("[data-read]")).not.toContain("Two.");
    await page.click('[data-read] [data-fold="picks"]');
    expect(await text("[data-read]")).toContain(`${GONE}Not a parsed paper in your corpus, p. 2: Two.`);
    await page.click('[data-read] [data-fold="section"]');
    expect(await text("[data-read]")).not.toContain("brief: one");
    expect(await text("[data-read]")).toContain("brief: two");
  });

  it("opens the picks from the count and folds a section from the gutter in Edit, writing nothing", async () => {
    const { page } = app;
    await page.click('[data-outline-view="edit"]');
    await page.waitForSelector(".cm-picks-count strong");
    expect(await text(".cm-content")).not.toContain("Two.");
    await page.click(".cm-picks-count");
    await page.waitForSelector(".cm-not-in-ledger");
    expect(await text(".cm-content")).toContain("Two.");
    await page.evaluate(() => [...document.querySelectorAll<HTMLElement>(".cm-foldGutter .cm-gutterElement span")][1]!.click());
    await page.waitForSelector(".cm-foldPlaceholder");
    expect(await text(".cm-content")).not.toContain("brief: one");
    expect(await text("[data-outline]")).toContain("Saved on disk");
    expect(readFileSync(file, "utf8")).toBe(OUTLINE);
  });

  it.each(["light", "dark"])("has no serious violation and no horizontal scroll in any view, open or folded, in the %s theme", async (theme) => {
    const { page } = app;
    const press = (selector: string) => page.evaluate((found) => document.querySelector<HTMLElement>(found)!.click(), selector);
    const sound = async (where: string) => {
      expect(await seriousViolations(page), where).toEqual([]);
      expect(await hasHorizontalScroll(page), where).toBe(false);
    };
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await page.reload();
      await page.waitForSelector("[data-picks-fold] strong");
      if (tier === "narrow") {
        await page.locator('[aria-label="Screens"] [role="tab"]::-p-text(Draft)').click();
        await page.locator('[data-split] [role="tab"]::-p-text(Outline)').click();
      }
      await page.waitForFunction(() => document.querySelector("[data-outline]")!.checkVisibility());
      await sound(`Sections at ${width}`);
      await press("[data-picks-fold]");
      await sound(`Sections open at ${width}`);
      await press('[data-outline-view="read"]');
      await page.waitForSelector('[data-read] [data-fold="picks"] strong');
      await press('[data-read] [data-fold="picks"]');
      await sound(`Read open at ${width}`);
      await press('[data-outline-view="edit"]');
      await page.waitForSelector(".cm-picks-count strong");
      await page.click(".cm-picks-count");
      await page.waitForSelector(".cm-not-in-ledger");
      await sound(`Edit open at ${width}`);
    }
    expect(app.problems).toEqual([]);
  });
});
