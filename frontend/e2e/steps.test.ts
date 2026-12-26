import { utimesSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { clickTool, goToStart } from "./page-checks";
import { cliJson, projectState, smallTargets } from "./reads";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const MENU = 'nav[aria-label="Draft steps"]';
const ICONS = 'nav[aria-label="Draft steps, icons"]';
const PALETTE = "[data-step-palette]";
const VIEW = "[data-step-view]";

interface Steps {
  stages: { id: string; state: string; tasks: { id: string; state: string }[] }[];
}

const WORDS: Readonly<Record<string, string>> = {
  done: "done",
  current: "current",
  pending: "pending",
  not_used: "not used",
  unrecorded: "not tracked",
  unknown: "unknown",
};

const MAPPED: Readonly<Record<string, string>> = { scope: "scope", outline: "outline", content: "draft.write", references: "output.references", render: "output.render", style: "check.prose" };

async function groups(page: Page): Promise<string[]> {
  return page.$$eval(`${MENU} [data-group] h3`, (found) => found.map((heading) => heading.textContent ?? ""));
}

async function goTo(page: Page, step: string): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/drafts/dt-overview/survey?step=${step}`);
  await page.waitForSelector(`${VIEW}[data-step="${step}"]`);
}

async function logged(page: Page, said: string): Promise<void> {
  await page.waitForFunction((words) => document.querySelector('[role="log"]')?.textContent?.includes(words), { timeout: 60_000 }, said);
}

async function openPalette(page: Page): Promise<void> {
  await page.click(`${MENU} [data-menu-mode="advanced"]`);
  await page.click(`${MENU} [data-add-step]`);
  await page.waitForSelector(PALETTE);
}

async function tick(page: Page, id: string): Promise<void> {
  await page.click(`${PALETTE} [data-tick="${id}"]`);
}

function buildTheOverlapIndexBeforeTheOpenedPageDoes(project: string): void {
  cliJson(project, ["chitragupta.review", "verbatim-cards", SURVEY]);
}

describe("the draft's steps, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let before: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    const earlier = new Date(Date.now() - 86_400_000);
    utimesSync(join(app.project, SURVEY), earlier, earlier);
    buildTheOverlapIndexBeforeTheOpenedPageDoes(app.project);
    await goToStart(page, "#/drafts/dt-overview/survey");
    await page.reload();
    await page.waitForSelector(`${MENU} [data-step-id]`);
    before = projectState(app.project);
  });

  afterAll(() => app?.close());

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [375, "narrow"],
  ] as const)("draws the steps at %ipx with no horizontal scroll", async (width, tier) => {
    await atWidth(page, width, tier);
    if (tier === "medium") expect(await page.$(ICONS)).not.toBeNull();
    else expect(await page.$(MENU)).not.toBeNull();
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("draws the guided groups, and marks each mapped step as dossier status --steps reports it", async () => {
    await atWidth(page, 1440, "wide");
    expect(await groups(page)).toEqual(["Prepare", "Draft", "Review", "Cost", "Backup"]);
    expect(await page.$eval(`${MENU} [aria-current="page"]`, (found) => found.getAttribute("data-step-id"))).toBe("content");
    expect(await page.$eval(`${MENU} [data-step-id="tokens"]`, (found) => found.textContent?.trim())).toBe("Tokens");
    const steps = cliJson<{ dossiers: Steps[] }>(app.project, ["chitragupta.draft", "dossier", "status", SURVEY, "--steps"]).dossiers[0]!;
    for (const [step, id] of Object.entries(MAPPED)) {
      const [stageId, taskId] = id.split(".");
      const stage = steps.stages.find((found) => found.id === stageId)!;
      const state = taskId ? stage.tasks.find((task) => task.id === taskId)?.state : stage.state;
      const said = await page.$eval(`${MENU} [data-step-id="${step}"]`, (found) => found.textContent ?? "");
      if (state) expect(said).toContain(WORDS[state]);
    }
  });

  it("shows one Backup step, opens it from an old step's link, and finds it by that step's name", async () => {
    const backup = () => page.$$eval(`${MENU} [data-group="backup"] [data-step-id]`, (found) => found.map((button) => button.textContent?.trim()));
    expect(await backup()).toEqual(["Versions"]);
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?step=rollback&version=001&pane=draft"));
    await page.waitForSelector(`${VIEW}[data-step="versions"]`);
    await page.waitForFunction(() => location.hash === "#/drafts/dt-overview/survey?step=versions&pane=draft");
    await openPalette(page);
    expect(await backup()).toEqual(["Versions"]);
    await page.type(`${PALETTE} [data-palette-search]`, "Roll back");
    expect(await page.$$eval(`${PALETTE} label:has([data-tick])`, (found) => found.map((label) => label.querySelector("input")?.dataset.tick))).toEqual(["versions"]);
    await page.click(`${PALETTE} [data-palette-done]`);
    await page.waitForFunction((palette) => !document.querySelector(palette), {}, PALETTE);
    await page.click(`${MENU} [data-menu-mode="guided"]`);
    await goTo(page, "content");
  });

  it("adds a step with + Add a step, brings the Dossier group with a Dossier step, hides an unticked guided step, and resets", async () => {
    await openPalette(page);
    await tick(page, "status");
    await tick(page, "scope");
    await page.waitForFunction((menu) => [...document.querySelectorAll(`${menu} [data-group] h3`)].some((found) => found.textContent === "Dossier"), {}, MENU);
    expect(await page.$(`${MENU} [data-step-id="scope"]`)).toBeNull();
    const kept = await page.evaluate((key) => localStorage.getItem(key), `chitragupta.steps.${SURVEY}`);
    expect(JSON.parse(kept!)).toContain("status");
    await page.type(`${PALETTE} [data-palette-search]`, "verbatim locate");
    expect(await page.$$eval(`${PALETTE} label:has([data-tick])`, (found) => found.map((label) => label.textContent?.trim()))).toEqual(["Verbatim"]);
    await page.click(`${PALETTE} [data-reset-guided]`);
    await page.click(`${PALETTE} [data-palette-done]`);
    await page.waitForFunction((palette) => !document.querySelector(palette), {}, PALETTE);
    expect(await groups(page)).toEqual(["Prepare", "Draft", "Review", "Cost", "Backup"]);
    expect(await page.$(`${MENU} [data-step-id="scope"]`)).not.toBeNull();
  });

  it("shows a step the link names though it is not ticked, and runs its read to the console", async () => {
    await goTo(page, "status");
    expect(await page.$eval("[data-not-ticked]", (found) => found.textContent ?? "")).toContain("Not in your steps");
    await page.waitForSelector(`${VIEW} [data-run-form] button[type=submit]`);
    await page.click(`${VIEW} [data-run-form] button[type=submit]`);
    await logged(page, "chitragupta draft dossier status");
  });

  it("runs Verbatim's Locate… from a form in words, printing the CLI's answer", async () => {
    await goTo(page, "verbatim");
    expect(await page.$$eval(`${VIEW} [data-run]`, (found) => found.map((button) => button.textContent))).toEqual(["Scan", "File scan report", "Overlap", "Locate…", "Recheck", "Re-file the verbatim report", "Verbatim cards"]);
    await page.click(`${VIEW} [data-run="GET /api/review/verbatim/locate"]`);
    await page.waitForSelector(`${VIEW} [data-run-form] #command-field-citekey`);
    const labels = await page.$$eval(`${VIEW} [data-run-form] label`, (found) => found.map((label) => label.textContent ?? ""));
    expect(labels.join(" ")).not.toContain("--");
    await page.type(`${VIEW} #command-field-citekey`, PAPERS[1]!);
    await page.type(`${VIEW} #command-field-phrases`, "digital twin");
    await page.click(`${VIEW} [data-run-form] button[type=submit]`);
    await logged(page, "review verbatim locate");
  });

  it("answers Gate from the toolbar in the console", async () => {
    await goTo(page, "content");
    await clickTool(page, "gate");
    await logged(page, "chitragupta draft gate");
  });

  it("opens a group's steps from its icon, and returns focus to the icon strip when the sheet closes", async () => {
    await atWidth(page, 1024, "medium");
    await page.locator(`${ICONS} button[aria-label="Review"]`).click();
    await page.waitForSelector(`[role="dialog"] ${MENU}`);
    expect(await page.$$eval(`[role="dialog"] ${MENU} [data-group] h3`, (found) => found.map((heading) => heading.textContent))).toEqual(["Review"]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
    expect(await page.evaluate(() => document.activeElement?.getAttribute("aria-label"))).toBe("Review");
    await atWidth(page, 1440, "wide");
  });

  it("gives every control a 44px target at 375px", async () => {
    await atWidth(page, 375, "narrow");
    expect(await smallTargets(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation on the menu and the palette in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await page.waitForSelector(`${MENU} [data-step-id], ${ICONS} button`);
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1024, "medium");
    await page.locator(`${ICONS} button[aria-label="Show the draft steps"]`).click();
    await page.waitForSelector(`[role="dialog"] ${MENU}`);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await atWidth(page, 1440, "wide");
    await openPalette(page);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.click(`${MENU} [data-menu-mode="guided"]`);
  });

  it("wrote nothing in the project", () => {
    expect(projectState(app.project)).toBe(before);
  });

  it("runs Text overlap as the overlap read and Verbatim's Scan read, each building its index in content/overlap", async () => {
    await goTo(page, "overlap");
    await page.waitForSelector(`${VIEW} [data-run-form]`);
    expect(await page.$(`${VIEW} [data-run]`)).toBeNull();
    expect(await page.$eval(`${VIEW} [data-run-form]`, (found) => found.getAttribute("data-for"))).toBe("GET /api/review/verbatim/overlap");
    await page.type(`${VIEW} #command-field-citekey`, PAPERS[1]!);
    await page.click(`${VIEW} [data-run-form] button[type=submit]`);
    await logged(page, "chitragupta review verbatim overlap");
    await goTo(page, "verbatim");
    await page.click(`${VIEW} [data-run="GET /api/review/verbatim/scan"]`);
    await logged(page, "chitragupta review verbatim scan");
  });
});
