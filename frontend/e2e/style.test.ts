import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, violationsUnderThePointer } from "./harness";
import { smallTargets } from "./reads";
import { DISMISSED, STYLED } from "./style-cards";
import { add, check, confirm, counted, learnt, open, openPicker, PAPERS, PICKER, plantFindings, plantNote, plantPatterns, pressText, SURVEY, words } from "./style-kit";

const LIVE = "[data-style-findings]";
const PAGE = "[data-style-page]";
const SIZES = [[1440, "wide"], [1024, "medium"], [390, "narrow"]] as const;

describe("the Style step on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    plantFindings(app);
    await open(page, "check", "[data-style-check]");
  });

  afterAll(() => app?.close());

  const at = async (width: number, tier: string) => {
    await atWidth(page, width, tier);
    await still(page);
  };

  it("lists the findings of a check, fixes one in the file, and dismisses and restores another", async () => {
    await check(page);
    expect(await words(page, LIVE)).toContain("Obviously");
    for (const [width, tier] of SIZES) await at(width, tier);
    expect(await smallTargets(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
    await pressText(page, LIVE, "Delete “Obviously”");
    await page.waitForSelector("[data-confirm-go]:not([disabled])");
    expect(await words(page, "[data-confirm-write]")).toContain("Line 5: “Obviously” is deleted: “The twin is comprised of three parts, and we utilize it.”");
    await confirm(page);
    await page.waitForFunction((where) => !document.querySelector(where)?.textContent?.includes("Obviously"), {}, LIVE);
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toContain("It holds. The twin is comprised of three parts, and we utilize it.");
    const id = await page.$eval(`${LIVE} [data-style-finding]:has([data-dismiss])`, (found) => found.getAttribute("data-style-finding")!);
    await page.click(`[data-style-finding="${id}"] [data-dismiss]`);
    await page.type(`[data-style-finding="${id}"] input`, "house usage");
    await pressText(page, `[data-style-finding="${id}"]`, "Dismiss");
    await page.waitForSelector(`[data-style-dismissed] [data-style-finding="${id}"]`);
    expect(readFileSync(join(app.project, DISMISSED), "utf8")).toContain("house usage");
    await page.click("[data-style-dismissed] summary");
    await pressText(page, `[data-style-finding="${id}"]`, "Restore");
    await page.waitForSelector(`${LIVE} [data-style-finding="${id}"]`);
    expect(readFileSync(join(app.project, DISMISSED), "utf8")).not.toContain("house usage");
    expect(STYLED).toContain("Obviously");
    expect(app.problems).toEqual([]);
  });

  it("shows a finding in the draft at its line", async () => {
    await page.click(`${LIVE} a`);
    await page.waitForSelector("[data-read] [data-target]");
    await open(page, "check", LIVE);
    expect(app.problems).toEqual([]);
  });

  it("asks for papers first, takes a mix of a collection and a paper, and measures it once", async () => {
    app.expected.push("404 /api/draft/dossier/style?draft=content%2Fdrafts%2Fdt-overview%2Fsurvey.md");
    await open(page, "papers", "[data-no-papers]");
    for (const [width, tier] of [...SIZES].reverse()) {
      await atWidth(page, width, tier);
      await openPicker(page);
      await mixed(page);
      if (tier === "wide") continue;
      await page.keyboard.press("Escape");
      await page.waitForSelector(PICKER, { hidden: true });
    }
    // A change of tier lays the step out anew.
    for (const [width, tier] of [SIZES[1], SIZES[0]]) {
      await atWidth(page, width, tier);
      await counted(page, "4 different papers");
    }
    await page.click("[data-measure]");
    await confirm(page);
    await page.waitForSelector("[data-measured]", { timeout: 60_000 });
    expect(await words(page, "[data-style-source]")).toBe("Digital Twins collection, 2 single papers · 4 papers in all");
    expect(learnt(app)).toBe(true);
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-choose-papers"))).toBe(true);
    expect(app.problems).toEqual([]);
  });

  it("shows the agent's patterns, the notes, the clashes and a line it cannot read", async () => {
    plantNote(app, PAPERS[0], "Opens on the problem before it names the approach.");
    plantPatterns(app, "  a wrapped line\n");
    await open(page, "check", LIVE);
    await open(page, "papers", "[data-observed]");
    expect(await words(page, "[data-notes] summary")).toBe("Notes: 1 up to date · 0 out of date · 3 missing");
    await page.click("[data-notes] summary");
    await page.click(`[data-note="${PAPERS[0]}"] button`);
    await page.waitForSelector("[data-note-text]");
    await page.click("[data-observed] summary");
    expect(await words(page, "[data-clashes]")).toContain("Related work in the order of its dates: the standard wins.");
    expect(await words(page, "[data-unreadable]")).toContain("expected a conflict field");
    for (const [width, tier] of SIZES) await at(width, tier);
    expect(await smallTargets(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
    expect(app.problems).toEqual([]);
  });

  it("opens the picker with the present choice, and leaves it as it was on Escape", async () => {
    await openPicker(page);
    await page.waitForFunction((where) => document.querySelectorAll(`${where} [data-chip]`).length === 3, {}, PICKER);
    await page.keyboard.press("Escape");
    await page.waitForSelector(PICKER, { hidden: true });
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-choose-papers"))).toBe(true);
  });

  it("fills the agent's box once the draft is handed over, and sends nothing", async () => {
    await page.waitForSelector("[data-style-hand]");
    expect(await page.$eval("[data-ask-read]", (found) => (found as HTMLButtonElement).disabled)).toBe(true);
    await page.locator("[data-style-hand]").click();
    await page.waitForSelector("[data-ask-read]:not([disabled])");
    await page.click("[data-ask-read]");
    await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement).value.includes("learnt-style.md"));
    expect(await page.$$eval(`${PAGE} [role=alert]`, (found) => found.length)).toBe(0);
    expect(app.problems).toEqual([]);
  });

  it("offers the same picker in a new draft", async () => {
    await page.evaluate(() => (location.hash = "#/"));
    await page.waitForSelector('[data-genre="survey"]');
    await page.click('[data-genre="survey"]');
    await pressRole(page, "tab", "Advanced");
    await pressRole(page, "tab", "4 Outline");
    await page.evaluate(() => [...document.querySelectorAll("label")].find((found) => found.textContent?.includes("Learn the style"))!.click());
    await page.waitForSelector(`${PICKER} [data-pick]`);
    await add(page, "collection:twins");
    await counted(page, "3 different papers");
    expect(await violationsUnderThePointer(page, `${PICKER} [data-pick="paper:${PAPERS[0]}"]`)).toEqual([]);
    for (const [width, tier] of SIZES) {
      await at(width, tier);
      const inView = await page.evaluate(() => {
        const create = [...document.querySelectorAll("button")].find((found) => found.textContent?.trim() === "Create draft")!;
        create.scrollIntoView();
        const { top, bottom } = create.getBoundingClientRect();
        return top >= 0 && bottom <= innerHeight;
      });
      expect(inView).toBe(true);
    }
    expect(app.problems).toEqual([]);
  });
});

// A collection, and two papers, one of which it holds already.
async function mixed(page: Page): Promise<void> {
  expect(await page.$$(`${PICKER} input:not([type=search])`)).toHaveLength(0);
  await still(page);
  await add(page, "collection:twins");
  await counted(page, "3 different papers");
  await add(page, `paper:${PAPERS[1]}`);
  await counted(page, "One is in more than one of your choices.");
  await add(page, `paper:${PAPERS[3]}`);
  await counted(page, "4 different papers");
  await page.type(`${PICKER} input`, "interop");
  await page.waitForFunction((where) => document.querySelectorAll(`${where} [data-pick]`).length === 1, {}, PICKER);
  await still(page);
}

async function still(page: Page): Promise<void> {
  expect(await hasHorizontalScroll(page)).toBe(false);
  expect(await seriousViolations(page)).toEqual([]);
}

async function pressRole(page: Page, role: string, label: string): Promise<void> {
  // Not ::-p-aria: Firefox searches its accessibility tree anew for each look, over a second at rest and without end on a
  // busy machine.
  await page.locator(`[role="${role}"]::-p-text(${label})`).click();
}
