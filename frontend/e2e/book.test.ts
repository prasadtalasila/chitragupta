import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { cliJson, projectState, smallTargets } from "./reads";

const BOOK = "content/drafts/twin-basics";
const SUBWAY = 'nav[aria-label="Book pipeline"]';
const SCREENSHOTS = process.env.E2E_SCREENSHOTS;

interface Pipeline {
  current: string;
  stops: { id: string; label: string; state: string }[];
  units: { chapters: { title: string; state: string }[] };
}

const WORDS: Readonly<Record<string, string>> = {
  done: "done",
  problems: "has problems",
  pending: "pending",
  changed: "changed since sign-off",
  current: "current",
  blocked: "blocked",
  ready: "ready",
  assembled: "assembled",
  stale: "stale",
  unrecorded: "not recorded",
  accepted: "accepted",
  unwritten: "unwritten",
  drafted: "drafted",
};

async function drawn(page: Page): Promise<string[]> {
  return page.$$eval(`${SUBWAY} a`, (links) => links.map((link) => (link.textContent ?? "").replace(/\s+/g, " ").trim().slice(1)));
}

async function sheetSays(page: Page, button: string): Promise<string> {
  await page.locator(`[data-pane="stop"] button::-p-text(${button})`).click();
  await page.waitForSelector('[role="dialog"][data-state="open"] li');
  const said = await page.$eval('[role="dialog"][data-state="open"]', (dialog) => dialog.textContent ?? "");
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector('[role="dialog"][data-state="open"]'));
  return said;
}

describe("the book, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let before: string;

  beforeAll(async () => {
    app = await launch({ sample: true, start: `#/book/${BOOK}` });
    page = app.page;
    await page.waitForSelector(`${SUBWAY} a`);
    before = projectState(app.project);
  });

  afterAll(() => app?.close());

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [375, "narrow"],
  ] as const)("draws the book at %ipx with no horizontal scroll", async (width, tier) => {
    await atWidth(page, width, tier);
    if (SCREENSHOTS) await page.screenshot({ path: `${SCREENSHOTS}/book-${width}.png` });
    if (tier === "medium") expect(await page.$('nav[aria-label="Book pipeline, dots"]')).not.toBeNull();
    else expect(await page.$(SUBWAY)).not.toBeNull();
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("draws each stop and chapter as spec status --pipeline and unit status report them", async () => {
    await atWidth(page, 1440, "wide");
    const pipeline = cliJson<Pipeline>(app.project, ["chitragupta.draft", "spec", "status", BOOK, "--pipeline"]);
    const units = cliJson<{ chapters: { title: string; state: string }[] }>(app.project, ["chitragupta.draft", "unit", "status", BOOK]);
    expect(units.chapters).toEqual(pipeline.units.chapters);
    const expected = pipeline.stops.flatMap((stop) => [
      `${stop.label}, ${WORDS[stop.state]}`,
      ...(stop.id === "chapters" ? units.chapters.map((chapter, index) => `Chapter ${index + 1}, ${chapter.title}, ${WORDS[chapter.state]}`) : []),
    ]);
    expect(await drawn(page)).toEqual(expected);
    const current = await page.$eval(`${SUBWAY} [aria-current="step"]`, (link) => link.textContent ?? "");
    expect(current).toContain(pipeline.stops.find((stop) => stop.id === pipeline.current)!.label);
    expect(await drawn(page)).toContain("Sign-off 2, not recorded");
  });

  it("draws Gate disabled on Assemble until book.tex exists", async () => {
    await page.locator(`${SUBWAY} a::-p-text(Assemble)`).click();
    await page.waitForSelector('[data-pane="stop"] [data-action="gate"]');
    expect(await page.$eval('[data-pane="stop"] [data-action="gate"]', (button) => button.getAttribute("aria-disabled"))).toBe("true");
  });

  it("runs Assemble's registry check from its row, filling in the book, and prints it to the console", async () => {
    expect(await page.$$eval('[data-pane="stop"] [data-run]', (buttons) => buttons.map((button) => button.textContent))).toEqual([
      "Build",
      "Build the back matter",
      "Build the index",
      "Check",
      "Excerpt",
    ]);
    await page.click('[data-pane="stop"] [data-run="GET /api/draft/registry/check"]');
    await page.waitForFunction(() => document.querySelector('[role="log"]')?.textContent?.includes(`draft registry check`), { timeout: 60_000 });
    expect(await page.$('[data-pane="stop"] [data-field="book"]')).toBeNull();
    expect(await page.$eval('[role="log"]', (log) => log.textContent ?? "")).not.toContain("--book");
  });

  it("answers Spec status and Show outline from the core", async () => {
    await page.locator(`${SUBWAY} a::-p-text(Sign-off 1)`).click();
    await page.waitForFunction(() => document.querySelector('[data-pane="stop"] h3')?.textContent?.startsWith("Sign-off 1"));
    const status = cliJson<{ state: string }>(app.project, ["chitragupta.draft", "spec", "status", BOOK]);
    expect(await sheetSays(page, "Spec status")).toContain(`State: ${status.state}`);
    expect(await sheetSays(page, "Show outline")).toContain("[ch-staleness]");
    expect(await page.$eval('[data-action="sign-outline"]', (button) => button.getAttribute("aria-disabled"))).toBeNull();
  });

  it("opens a stop's panel in a bottom sheet at 375px, with 44px targets", async () => {
    await atWidth(page, 375, "narrow");
    expect(await smallTargets(page)).toEqual([]);
    await page.locator(`${SUBWAY} a::-p-text(Assemble)`).click();
    await page.waitForSelector('[role="dialog"][data-state="open"] [data-action="assemble"]');
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
    await atWidth(page, 1440, "wide");
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await page.waitForSelector(`${SUBWAY} a`);
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
  });

  it("wrote nothing in the project", () => {
    expect(projectState(app.project)).toBe(before);
  });
});
