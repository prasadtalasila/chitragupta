import { readFileSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import type { Pipeline } from "./book-kit";
import { cliJson } from "./reads";

const CHAPTER = "content/drafts/dt-overview/trust-chapter.tex";
const BOOK = "content/drafts/twin-basics";
const LINE = "[data-next]";
const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SUBWAY = 'nav[aria-label="Book pipeline"]';
const WAIT = { timeout: 60_000 };

async function says(page: Page, words: string): Promise<void> {
  await page.waitForFunction((where, said) => document.querySelector(where)?.textContent?.includes(`Next: ${said}`), WAIT, LINE, words);
}

describe("the next line, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  const core = () => cliJson<{ dossiers: { next: { said: string } }[] }>(app.project, ["chitragupta.draft", "dossier", "status", CHAPTER, "--steps"]).dossiers[0]!.next.said;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS });
    page = app.page;
    const now = new Date();
    utimesSync(join(app.project, CHAPTER), now, now);
    utimesSync(join(app.project, "content", "review", "dt-overview", "trust-chapter.agenda.json"), new Date(now.getTime() - 60_000), new Date(now.getTime() - 60_000));
    await atWidth(page, 1440, "wide");
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/trust-chapter"));
  });

  afterAll(() => app?.close());

  it("says under the toolbar what the core says, and marks the step", async () => {
    await says(page, "the draft changed since its review.");
    expect(core()).toBe("the draft changed since its review.");
    expect(await page.$eval("[data-step-next]", (found) => found.closest("[data-step-id]")!.getAttribute("data-step-id"))).toBe("report");
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("moves on after the review is run again, with no reload", async () => {
    await page.click(`${LINE} [data-next-go]`);
    await page.waitForSelector('[data-step="report"] [data-run="POST /api/review/agenda"]');
    await page.evaluate(() => ((window as unknown as { kept: boolean }).kept = true));
    await page.click('[data-step="report"] [data-run="POST /api/review/agenda"]');
    await page.waitForFunction((where) => /Next: (\d+ findings?|ready|nothing)/.test(document.querySelector(where)?.textContent ?? ""), WAIT, LINE);
    await says(page, core());
    expect(await page.evaluate(() => (window as unknown as { kept: boolean }).kept)).toBe(true);
  });

  it("shows on a phone, over the text, with no sideways scroll", async () => {
    await atWidth(page, 390, "narrow");
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/trust-chapter?step=content"));
    await page.waitForSelector(LINE, { visible: true });
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
  });

  it("says on each stage of a book what the core says it needs next", async () => {
    const pipeline = cliJson<Pipeline>(app.project, ["chitragupta.draft", "spec", "status", BOOK, "--pipeline"]);
    await page.evaluate((book) => (location.hash = `#/book/${book}`), BOOK);
    await page.waitForSelector(`${SUBWAY} a`);
    for (const [stage, stop] of [["Outline", "signoff_1"], ["Chapters", "chapters"], ["Assemble", "assemble"], ["Read", "signoff_2"]] as const) {
      await page.locator(`${SUBWAY} a::-p-text(${stage})`).click();
      const { said } = pipeline.stops.find((found) => found.id === stop)!.next!;
      await says(page, said);
    }
  });

  it("asks for a changed outline to be signed again", async () => {
    const spec = join(app.project, "content", "specs", "twin-basics", "spec.md");
    writeFileSync(spec, readFileSync(spec, "utf8").replace("Model, shadow, twin --", "Model, shadow and twin --"));
    await page.evaluate((book) => (location.hash = `#/book/${book}?stop=outline`), BOOK);
    await page.reload();
    await says(page, "sign the outline again; Vocabulary and levels of integration changed.");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
