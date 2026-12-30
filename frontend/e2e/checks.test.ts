import { readFileSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, violationsUnderThePointer } from "./harness";
import { cliJson, smallTargets } from "./reads";

const SURVEY = "content/drafts/dt-overview/survey.md";
const AT = "#/drafts/dt-overview/survey";
const READY = (aid: string) => `[data-check-detail="${aid}"]:not([aria-busy])`;
const READ = "[data-read-side] [data-read]";

interface Results {
  checks: { aid: string; said: string | null; stale: boolean; findings: { id: string; line: number | null; text: string }[] }[];
}

function results(app: App, aid: string) {
  return cliJson<Results>(app.project, ["chitragupta.review", "results", SURVEY, "--aid", aid]).checks.find((each) => each.aid === aid)!;
}

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready);
}

const words = (page: Page, selector: string) => page.$eval(selector, (found) => found.textContent!.replace(/\s+/g, " ").trim());
const place = (page: Page) => page.$eval(`${READ} [data-target]`, (found) => ({ line: Number((found as HTMLElement).dataset.line), text: found.textContent!.replace(/\s+/g, " ") }));

describe("the Checks page, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: [], start: "" });
    page = app.page;
    const earlier = new Date(Date.now() - 86_400_000);
    utimesSync(join(app.project, SURVEY), earlier, earlier);
    await go(page, `${AT}?step=uncited`, READY("uncited"));
  });

  afterAll(() => app?.close());

  it("opens the check an old step's link names, with the core's own sentence and findings", async () => {
    expect(page.url()).toMatch(/\?step=checks&check=uncited$/);
    const uncited = results(app, "uncited");
    expect(await words(page, "[data-check-said]")).toBe(uncited.said);
    expect(await page.$$eval("[data-finding]", (rows) => rows.length)).toBe(uncited.findings.length);
    expect(await page.$$eval("[data-checks-group] h2", (found) => found.map((heading) => heading.textContent))).toEqual(["Do the sources hold?", "Is the wording mine?", "Is the argument supported?", "Can this reader follow it?", "Who wrote it?"]);
  });

  it("files a report again and shows what it holds", async () => {
    await page.click('[data-check="authorship"]');
    await page.waitForSelector(READY("authorship"));
    expect(await words(page, "[data-check-said]")).toBe("Not run yet.");
    await page.click("[data-check-run]");
    await page.waitForFunction(() => document.querySelector("[data-check-run]")?.textContent === "Run again", { timeout: 120_000 });
    await page.waitForSelector(`${READY("authorship")} [data-authors]`);
    expect(await words(page, "[data-check-said]")).toBe(results(app, "authorship").said);
  });

  it("runs all but the slow ones, filing no PDF, and offers to make the open check's", async () => {
    const last = page.waitForResponse((response) => response.url().endsWith("/api/review/authorship/write"), { timeout: 120_000 });
    await page.click("[data-checks-all]");
    await last;
    await page.waitForFunction(() => document.querySelector("[data-checks-all]")?.textContent === "Run all but slow", { timeout: 120_000 });
    expect(await page.$$eval("[data-check]", (rows) => rows.map((row) => row.textContent!).filter((text) => text.includes("failed")))).toEqual([]);
    await page.click('[data-check="uncited"]');
    await page.waitForSelector(READY("uncited"));
    await page.click("[data-check-download]");
    await page.waitForSelector("[data-download]");
    expect(await page.$$eval("[data-download]", (items) => items.map((item) => item.textContent))).toEqual(["Make the PDF", "Markdown", "JSON"]);
    await page.keyboard.press("Escape");
  });

  it("runs Verbatim's Locate… from More, printing the CLI's answer", async () => {
    await go(page, `${AT}?step=overlap`, READY("verbatim"));
    await page.click("[data-check-more] summary");
    await page.waitForSelector('[data-run="GET /api/review/verbatim/overlap"]');
    await page.click('[data-run="GET /api/review/verbatim/locate"]');
    await page.waitForSelector("[data-run-form] #command-field-citekey");
    await page.type("#command-field-citekey", "sample_dt_sync_2023");
    await page.type("#command-field-phrases", "digital twin");
    await page.click("[data-run-form] button[type=submit]");
    await page.waitForFunction(() => document.querySelector('[role="log"]')?.textContent?.includes("review verbatim locate"), { timeout: 60_000 });
    await page.click("[data-console-toggle]");
  });

  it("shows a finding at its line in the draft, with unsaved text in the editor too, and Back returns to the check", async () => {
    const { findings } = results(app, "uncited");
    const last = findings.at(-1)!;
    await go(page, `${AT}?step=content&mode=edit`, ".cm-content");
    await page.click(".cm-content");
    // The editor draws only the lines near its view, and it opens again at the first.
    await page.keyboard.down("Control");
    await page.keyboard.press("Home");
    await page.keyboard.up("Control");
    await page.keyboard.type("Not saved. ");
    await go(page, `${AT}?step=checks&check=uncited&mode=edit`, READY("uncited"));
    await page.$$eval("[data-finding] a", (links) => (links.at(-1) as HTMLElement).click());
    await page.waitForSelector(`${READ} [data-target]`);
    const shown = await place(page);
    expect(shown.line).toBeLessThanOrEqual(last.line!);
    expect(shown.text).toContain(last.text.replace(/\s+/g, " ").slice(0, 30));
    expect(await page.$eval(READ, (read) => {
      const [box, target] = [read.getBoundingClientRect(), read.querySelector("[data-target]")!.getBoundingClientRect()];
      return target.top >= box.top - 1 && target.top < box.bottom;
    })).toBe(true);
    expect(await page.$("[data-citation-steps], [data-not-cited]")).toBeNull();
    await page.goBack();
    await page.waitForSelector(READY("uncited"));
    await go(page, `${AT}?step=content&mode=edit`, ".cm-content");
    expect(await page.$eval(".cm-content", (found) => found.textContent)).toContain("Not saved.");
    await go(page, `${AT}?step=checks&check=uncited`, READY("uncited"));
  });

  it("warns that a report is older than the draft, and still opens the draft where the line was", async () => {
    const path = join(app.project, SURVEY);
    writeFileSync(path, `${readFileSync(path, "utf8").replace("\n\n", "\n\nOne more line.\n\nAnd another.\n\n")}`);
    const later = new Date(Date.now() + 60_000);
    utimesSync(path, later, later);
    await go(page, `${AT}?step=scope`, '[data-step="scope"]');
    await go(page, `${AT}?step=checks&check=synthesis`, READY("synthesis"));
    expect(await words(page, "[data-check-old]")).toBe("older than the draft");
    const { line } = results(app, "synthesis").findings[0]!;
    await page.click("[data-finding] a");
    await page.waitForSelector(`${READ} [data-target]`);
    expect((await place(page)).line).toBeLessThanOrEqual(line!);
  });

  it("is a list and then one check at 390px, and the browser's Back goes to the list", async () => {
    await atWidth(page, 390, "narrow");
    await go(page, `${AT}?step=checks`, "[data-checks-all]");
    expect(await page.$("[data-check-detail]")).toBeNull();
    expect(await smallTargets(page)).toEqual([]);
    await page.click('[data-check="quotation"]');
    await page.waitForSelector(READY("quotation"));
    expect(await page.$("[data-checks-all]")).toBeNull();
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await smallTargets(page)).toEqual([]);
    await page.goBack();
    await page.waitForSelector("[data-checks-all]");
    expect(await page.evaluate(() => document.activeElement?.getAttribute("data-check"))).toBe("quotation");
    await atWidth(page, 1440, "wide");
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await go(page, `${AT}?step=checks&check=uncited`, READY("uncited"));
    await page.reload();
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [390, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await page.waitForSelector(READY("uncited"));
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
    await page.waitForSelector('[data-step-id="outline"] > .ms-auto');
    expect(await violationsUnderThePointer(page, '[data-step-id="outline"]')).toEqual([]);
  });
});
