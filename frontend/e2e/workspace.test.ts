import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { type App, atWidth, FIREFOX, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";
import { clickTool, editorRoom, filterReads, holdResponses, logRoutes, routesSeen, type Hold } from "./page-checks";
import { cliJson } from "./reads";
import { clickOnCard, DISMISSED, dismissOnCard, FIXED, STYLED, withStyleFindings } from "./style-cards";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const TUTORIAL = "content/drafts/dt-overview/staleness-tutorial.md";
const OVERVIEW = "sample_dt_overview_2024";
const UNKNOWN = "sample_ml_anomaly_2023";
const START = "#/drafts/dt-overview/survey";
const READ = '[data-read-side] [data-read]';
const TOOLBAR = '[role="toolbar"][aria-label="Draft"]';
const ADDED = "A sentence the person added in the webapp.";
const TALL = "A long paragraph that wraps over many lines of the pane. ".repeat(400).trim();

function mode(page: Page): Promise<string | null> {
  return page.$eval("[data-document]", (found) => found.getAttribute("data-mode"));
}

async function modeIs(page: Page, want: string): Promise<void> {
  await page.waitForFunction((name) => document.querySelector("[data-document]")?.getAttribute("data-mode") === name, {}, want);
}

function withLinks(project: string): void {
  const path = join(project, SURVEY);
  const text = readFileSync(path, "utf8");
  if (!text.includes("(#nowhere)")) writeFileSync(path, `${text}\nSee [the gaps](#gaps) and [nowhere](#nowhere).\n`);
}

function withCitedLink(project: string): void {
  const path = join(project, SURVEY);
  const text = readFileSync(path, "utf8");
  if (!text.includes("(#elsewhere)")) writeFileSync(path, `${text}\nSee [elsewhere](#elsewhere) [@${OVERVIEW}].\n`);
}

async function pressModeKey(page: Page): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.down("Shift");
  await page.keyboard.press("KeyE");
  await page.keyboard.up("Shift");
  await page.keyboard.up("Control");
}

describe("the draft workspace, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let hold: Hold | null = null;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: START });
    page = app.page;
    await logRoutes(page);
    await page.waitForSelector(`${READ} h1`);
  });

  beforeEach(async () => {
    await atWidth(page, 1440, "wide");
    await page.evaluate((start) => {
      localStorage.clear();
      location.hash = start;
    }, START);
    await page.reload();
    await page.waitForSelector(`${READ} h1`);
  });

  afterEach(async () => {
    await hold?.release();
    hold = null;
  });

  afterAll(() => app?.close());

  it("opens the draft in Read, its citations chips titled from the ledger, with no style attribute", async () => {
    expect(await mode(page)).toBe("read");
    expect(await page.$eval(`${READ} h1`, (found) => found.textContent)).toBe("Digital Twins in Operation: a Short Survey of the Sample Corpus");
    const ledger = cliJson<{ rows: { citekey: string; title: string | null }[] }>(app.project, ["chitragupta.corpus", "ledger", "--list"]);
    const title = ledger.rows.find((row) => row.citekey === OVERVIEW)!.title!;
    await page.waitForFunction((key, want) => document.querySelector(`[data-citekey="${key}"] button`)?.textContent === `${key}, ${want}`, {}, OVERVIEW, title);
    expect(await page.$(`${READ} [style]`)).toBeNull();
    expect(await page.evaluate(() => localStorage.getItem("chitragupta.lastDraft"))).toBe(SURVEY);
  });

  it("gates the draft into the console, and marks the citekey the gate does not know", async () => {
    await clickTool(page, "gate");
    await textOf(page, "[data-console-log]", `$ chitragupta draft gate ${SURVEY}`);
    await page.waitForSelector(`${READ} [data-citekey="${UNKNOWN}"][data-unknown]`);
    expect(await page.$eval(`${READ} [data-citekey="${UNKNOWN}"] button`, (found) => found.textContent)).toContain("not a parsed paper in your corpus");
  });

  it("edits at a clicked block's line from Edit here, saves, and shows the saved text in Read", async () => {
    for (const pressed of [`${READ} h1`, "[data-edit-chosen]"]) await page.click(pressed);
    await modeIs(page, "edit");
    expect(await editorRoom(page)).toEqual({ height: true, above: true, open: "false" });
    await page.click("[data-edit-side] .cm-content");
    await page.keyboard.down("Control");
    await page.keyboard.press("End");
    await page.keyboard.up("Control");
    await page.keyboard.type(`\n${ADDED}\n`);
    await page.click("[data-editor-save]");
    await page.waitForFunction(() => document.querySelector('[aria-label="Draft editor"]')?.textContent?.includes("Saved on disk"));
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toContain(ADDED);
    await page.locator(`${TOOLBAR} [data-mode="read"]`).click();
    await modeIs(page, "read");
    await textOf(page, READ, ADDED);
  });

  it("fixes two style findings in the buffer, saves once, then dismisses a third with a reason kept in the dossier", async () => {
    await withStyleFindings(page, join(app.project, SURVEY));
    await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
    await clickOnCard(page, "DefectMarkers", "Delete “Obviously”");
    await clickOnCard(page, "ComprisedOf", "Replace with “comprises”");
    await textOf(page, "[data-edit-side] .cm-content", FIXED);
    expect([await page.$$eval("[data-fixed]", (found) => found.length), readFileSync(join(app.project, SURVEY), "utf8").includes(STYLED)]).toEqual([2, true]);
    await page.click("[data-editor-save]");
    await page.waitForFunction(() => document.querySelector('[aria-label="Draft editor"]')?.textContent?.includes("Saved on disk") && !document.querySelector("[data-fixed]"));
    await dismissOnCard(page, "Wordiness", "house usage");
    await filterReads(page, "[data-edit-side]", "Style", "dismissed", "Done 1");
    expect(readFileSync(join(app.project, SURVEY), "utf8") + readFileSync(join(app.project, DISMISSED), "utf8")).toMatch(new RegExp(`${FIXED}[^]*house usage`));
  });

  it("follows a link to a heading of the draft in Read, keeping the route, and ignores one to no heading", async () => {
    withLinks(app.project);
    await page.reload();
    await Promise.all([page.waitForSelector(`${READ} a[href="#gaps"]`), page.waitForSelector("[data-read-side] [data-cards-strip]")]);
    const route = await page.evaluate(() => location.hash);
    await page.click(`${READ} a[href="#gaps"]`);
    await page.waitForFunction(() => document.activeElement?.textContent === "5. Gaps");
    await page.waitForSelector(READ);
    const scrolled = await page.$eval(READ, (pane) => pane.scrollTop);
    expect(scrolled).toBeGreaterThan(0);
    await page.$eval(`${READ} a[href="#nowhere"]`, (link) => (link as HTMLElement).click());
    await page.evaluate(() => new Promise((done) => setTimeout(done, 300)));
    expect(await page.evaluate(() => location.hash), await routesSeen(page)).toBe(route);
    await page.waitForSelector(READ);
    expect(await page.$eval(READ, (pane) => [location.hash, pane.scrollTop])).toEqual([route, scrolled]);
  });

  it.skipIf(FIREFOX)("keeps the followed heading focused when the ledger's titles arrive after it", async () => {
    withLinks(app.project);
    const paused = (hold = await holdResponses(page, "*/api/corpus/ledger*"));
    await page.reload();
    await page.waitForSelector(`${READ} a[href="#gaps"]`);
    await page.click(`${READ} a[href="#gaps"]`);
    await page.waitForFunction(() => document.activeElement?.textContent === "5. Gaps");
    await new Promise((done) => setTimeout(done, 200));
    expect(paused.held.length).toBeGreaterThan(0);
    await paused.release();
    await page.waitForFunction((key) => document.querySelector(`[data-citekey="${key}"] button`)?.textContent?.startsWith(`${key}, `), {}, OVERVIEW);
    expect(await page.evaluate(() => document.activeElement?.textContent)).toBe("5. Gaps");
  });

  it.skipIf(FIREFOX)("keeps the route when a link the ledger's titles redrew away is followed", async () => {
    withCitedLink(app.project);
    const paused = (hold = await holdResponses(page, "*/api/corpus/ledger*"));
    await page.reload();
    const stale = (await page.waitForSelector(`${READ} a[href="#elsewhere"]`))!;
    const route = await page.evaluate(() => location.hash);
    await vi.waitFor(() => expect(paused.held.length).toBeGreaterThan(0));
    await paused.release();
    await page.waitForFunction((key) => document.querySelector(`[data-citekey="${key}"] button`)?.textContent?.startsWith(`${key}, `), {}, OVERVIEW);
    expect(await stale.evaluate((link) => link.isConnected)).toBe(false);
    await stale.evaluate((link) => (link as HTMLElement).click());
    await page.evaluate(() => new Promise((done) => setTimeout(done, 300)));
    expect(await page.evaluate(() => location.hash), await routesSeen(page)).toBe(route);
    await page.waitForSelector(READ);
  });

  it("puts Edit and Read side by side at 1440px, as tabs at 1024px, and disables it where the halves do not fit", async () => {
    await atWidth(page, 1440, "wide");
    await page.locator(`${TOOLBAR} [data-mode="split"]`).click();
    await modeIs(page, "split");
    await page.waitForSelector("[data-edit-side] .cm-content");
    const sides = await page.$$eval("[data-edit-side], [data-read-side]", (found) => found.map((side) => side.checkVisibility()));
    expect(sides).toEqual([true, true]);
    expect(await page.$('[aria-label="Side by side"][role="tablist"]')).toBeNull();
    await atWidth(page, 1024, "medium");
    await page.waitForSelector('[role="tablist"][aria-label="Side by side"]');
    await atWidth(page, 375, "narrow");
    await page.locator('[role="tab"]::-p-text(Draft)').click();
    await page.waitForFunction((bar) => !document.querySelector(`${bar} [data-mode="split"]`), {}, TOOLBAR);
    expect(await page.$(`${TOOLBAR} [data-more]`)).not.toBeNull();
    expect(await hasHorizontalScroll(page)).toBe(false);
    await atWidth(page, 1440, "wide");
    await page.locator(`${TOOLBAR} [data-mode="read"]`).click();
    await modeIs(page, "read");
  });

  it("keeps a side-by-side scroll into the middle of a tall block where it was put, in Edit and in Read", async () => {
    const path = join(app.project, SURVEY);
    writeFileSync(path, `${readFileSync(path, "utf8")}\n${TALL}\n`);
    await page.reload();
    await page.waitForSelector(`${READ} h1`);
    await page.locator(`${TOOLBAR} [data-mode="split"]`).click();
    await modeIs(page, "split");
    await page.waitForSelector("[data-edit-side] .cm-content");
    const settled = (selector: string) =>
      page.$eval(selector, async (pane) => {
        await new Promise((done) => setTimeout(done, 600));
        return pane.scrollTop;
      });
    const middle = await page.$eval(READ, (pane) => {
      const block = [...pane.querySelectorAll<HTMLElement>(":scope > [data-line]")].at(-1)!;
      pane.scrollTop = block.offsetTop + Math.round(block.offsetHeight / 2);
      return pane.scrollTop;
    });
    expect(await settled(READ)).toBe(middle);
    const SCROLLER = "[data-edit-side] .cm-scroller";
    await page.evaluate(() => new Promise((done) => setTimeout(done, 300)));
    const inside = await page.$eval(SCROLLER, (pane) => {
      pane.scrollTop = pane.scrollHeight - pane.clientHeight - 200;
      return pane.scrollTop;
    });
    expect(await settled(SCROLLER)).toBe(inside);
    await page.locator(`${TOOLBAR} [data-mode="read"]`).click();
    await modeIs(page, "read");
  });

  it(`switches Read and Edit with Ctrl+Shift+E${FIREFOX ? ", over Firefox's own binding" : ""}, and Esc in Edit with nothing unsaved goes back to Read`, async () => {
    await page.click(`${READ} h1`);
    await pressModeKey(page);
    await modeIs(page, "edit");
    await pressModeKey(page);
    await modeIs(page, "read");
    await pressModeKey(page);
    await modeIs(page, "edit");
    await page.waitForSelector("[data-edit-side] .cm-content");
    await page.click("[data-edit-side] .cm-content");
    await page.keyboard.press("Escape");
    await modeIs(page, "read");
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in Read and Edit in the %s theme", async (theme) => {
    await page.evaluate((name) => localStorage.setItem("chitragupta.theme", name), theme);
    await page.reload();
    await page.waitForSelector(`${READ} h1`);
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      if (tier === "narrow") await page.locator('[role="tab"]::-p-text(Draft)').click();
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
    await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
    await page.waitForSelector("[data-edit-side] .cm-content");
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator(`${TOOLBAR} [data-mode="read"]`).click();
  });

  it("opens another draft's own text in Edit when the workspace moves to it, and gives the first back its unsaved text", async () => {
    const editorText = () => page.$eval("[data-edit-side] .cm-content", (found) => (found as HTMLElement).innerText);
    await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
    await page.waitForSelector("[data-edit-side] .cm-content");
    await page.click("[data-edit-side] .cm-content");
    await page.keyboard.down("Control");
    await page.keyboard.press("Home");
    await page.keyboard.up("Control");
    await page.keyboard.type("Unsaved. ");
    await page.evaluate((path) => (location.hash = `#/drafts/${path}?mode=edit`), "dt-overview/staleness-tutorial");
    await page.waitForFunction(() => document.querySelector("[data-edit-side] .cm-content")?.textContent?.startsWith("# Detect a Stale Digital Twin"));
    expect(await textOf(page, '[aria-label="Draft editor"]', "Saved on disk")).toContain("Saved on disk");
    await page.evaluate(() => history.back());
    await page.waitForFunction(() => document.querySelector("[data-edit-side] .cm-content")?.textContent?.startsWith("Unsaved. "));
    expect(await editorText()).not.toContain("Detect a Stale");
    expect(readFileSync(join(app.project, TUTORIAL), "utf8")).not.toContain("Unsaved. ");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
