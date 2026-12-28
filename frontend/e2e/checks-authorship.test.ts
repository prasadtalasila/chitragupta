import { writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { writeAsAnaAndBen } from "./authors-kit";
import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { cliJson, smallTargets } from "./reads";

const SURVEY = "content/drafts/dt-overview/survey.md";
const AT = "#/drafts/dt-overview/survey";
const READY = (aid: string) => `[data-check-detail="${aid}"]:not([aria-busy])`;
const SLOW = 120_000;

interface Author {
  author: string;
  words: number;
  share: string;
}

interface Results {
  checks: { aid: string; authors: Author[]; findings: { citekey: string | null }[] }[];
}

function results(app: App, aid: string) {
  return cliJson<Results>(app.project, ["chitragupta.review", "results", SURVEY, "--aid", aid]).checks.find((each) => each.aid === aid)!;
}

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready);
}

const table = (page: Page) => page.$$eval("[data-author]", (rows) => rows.map((row) => ({ author: row.children[0]!.firstChild!.textContent!.trim(), words: Number(row.children[1]!.textContent), share: row.lastElementChild!.textContent! })));
const filedBy = (app: App) => results(app, "authorship").authors.map(({ author, words, share }) => ({ author, words, share }));
const idle = (page: Page) => page.waitForFunction(() => document.querySelector("[data-check-run]")?.textContent === "Run again", { timeout: SLOW });

describe("who wrote what, and reports read in place", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: [], start: "" });
    page = app.page;
    writeAsAnaAndBen(app);
    writeFileSync(join(app.project, "content/review/dt-overview/survey.retention.md"), "# Agent text retention\n\nHalf of it is still there.\n");
    await go(page, `${AT}?step=authorship`, READY("authorship"));
  }, SLOW);

  afterAll(() => app?.close());

  it("shows the authors as the filed report counts them", { timeout: SLOW }, async () => {
    await page.click("[data-check-run]");
    await idle(page);
    await page.waitForSelector("[data-authors]");
    const shown = await table(page);
    expect(shown).toEqual(filedBy(app));
    expect(shown.map((row) => row.author)).toEqual(expect.arrayContaining(["ana", "ben", "agents"]));
  });

  it("declares an author, files the report again, and puts the focus back on its button", { timeout: SLOW }, async () => {
    const before = await table(page);
    await page.click("[data-declare-author]");
    await page.waitForSelector("#command-field-author");
    expect(await page.$eval("#command-field-author", (box) => (box as HTMLInputElement).value)).toBe("agents");
    await page.click("[data-declare-form] button[type=submit]");
    await page.waitForSelector("[data-confirm-go]:not([disabled])");
    await page.click("[data-confirm-go]");
    await page.waitForFunction(() => !document.querySelector("[data-declare-form]"), { timeout: SLOW });
    await page.waitForSelector(READY("authorship"));
    const after = await table(page);
    expect(after).toEqual(filedBy(app));
    expect(after.find((row) => row.author === "agents")!.words).toBeGreaterThan(before.find((row) => row.author === "agents")!.words);
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-declare-author"))).toBe(true);
    await go(page, `${AT}?step=versions`, "[data-versions-snapshot]");
    expect(await page.$eval("[data-versions]", (found) => found.textContent)).not.toContain("Declare author");
  });

  it("keeps the focus on a form's button through its own run", { timeout: SLOW }, async () => {
    await go(page, `${AT}?step=checks&check=uncited`, READY("uncited"));
    await page.click("[data-check-more] summary");
    await page.waitForSelector("[data-check-more] [data-run]");
    await page.click('[data-check-more] [data-run="POST /api/review/uncited/write"]');
    await page.waitForSelector("[data-run-form] button[type=submit]");
    await page.focus("[data-run-form] button[type=submit]");
    const answered = page.waitForResponse((response) => response.url().endsWith("/api/review/uncited/write"), { timeout: SLOW });
    await page.keyboard.press("Enter");
    const focused = () => page.evaluate(() => document.activeElement?.matches("[data-run-form] button[type=submit]"));
    await page.waitForSelector("[data-run-form] button[aria-disabled]");
    expect(await focused()).toBe(true);
    await answered;
    await idle(page);
    expect(await focused()).toBe(true);
  });

  it("opens an old review page address at its check, and Back leaves it", async () => {
    await go(page, `${AT}?step=scope`, '[data-step="scope"]');
    await go(page, `${AT}/-/reviews/synthesis`, READY("synthesis"));
    expect(page.url()).toMatch(/survey\?step=checks&check=synthesis$/);
    await page.goBack();
    await page.waitForSelector('[data-step="scope"]');
    await go(page, `${AT}/-/reviews/agenda`, '[data-step="report"]');
  });

  it("narrows a check's findings, and its whole report, to the paper a link names", async () => {
    const { findings } = results(app, "provenance");
    const key = findings.find((each) => each.citekey)!.citekey!;
    await go(page, `${AT}/-/reviews/provenance?key=${key}`, `${READY("provenance")} [data-finding]`);
    expect(await page.$$eval("[data-finding]", (rows) => rows.length)).toBe(Math.min(20, findings.filter((each) => each.citekey === key).length));
    await page.click("[data-read-report]");
    await page.waitForSelector("[data-whole-report] [data-read] h2");
    const entries = () => page.$$eval("[data-whole-report] :is(li, tbody tr, p)", (found) => found.filter((each) => !(each as HTMLElement).hidden).length);
    const narrowed = await entries();
    expect(narrowed).toBeGreaterThan(0);
    expect(await page.$("[data-only-none]")).toBeNull();
    await page.click("[data-only-chip]");
    await page.waitForFunction(() => !document.querySelector("[data-only-chip]"));
    expect(await entries()).toBeGreaterThan(narrowed);
  });

  it("lists a report no check makes, and reads it whole", async () => {
    await page.click('[data-check="retention"]');
    await page.waitForFunction(() => document.querySelector("[data-whole-report]")?.textContent?.includes("Half of it is still there."));
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in the %s theme", { timeout: SLOW }, async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await go(page, `${AT}?step=checks&check=authorship&at=001`, READY("authorship"));
    await page.reload();
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [390, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await page.waitForSelector(`${READY("authorship")} [data-declare-form] button[type=submit]`);
      expect(await hasHorizontalScroll(page)).toBe(false);
      if (tier === "narrow") expect(await smallTargets(page)).toEqual([]);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await go(page, `${AT}?step=checks&check=provenance`, READY("provenance"));
    await page.click("[data-read-report]");
    await page.waitForSelector("[data-whole-report] [data-read]");
    expect(await seriousViolations(page)).toEqual([]);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await atWidth(page, 1440, "wide");
  });
});
