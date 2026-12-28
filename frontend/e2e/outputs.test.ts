import { mkdtempSync, readdirSync, readFileSync, rmSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, FIREFOX, launch, seriousViolations } from "./harness";
import { drag, linesOf } from "./pdf-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "dt-overview/survey";
const VIEW = "[data-step-view]";
const CARD = `${VIEW} [data-evidence]`;
const EVIDENCE = "content/rendered/dt-overview/survey.evidence.md";

// A PDF render compiles with LuaLaTeX, which takes a while.
const RENDERING = 180_000;

async function at(page: Page, step: string): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/drafts/${SURVEY}?step=${step}&pane=draft`);
  await page.waitForSelector(`${VIEW}[data-step="${step}"] button`);
}

// A single command's step shows its form; a step with several runs the one its button names.
async function wrote(page: Page, step: string, run?: string): Promise<string> {
  await at(page, step);
  await page.locator(run ? `${VIEW} [data-run="${run}"]` : `${VIEW} [data-run-form] button[type=submit]`).click();
  await page.waitForSelector(`${VIEW} [aria-label="Files written"], ${VIEW} [role="alert"]`, { timeout: RENDERING });
  return page.$eval(VIEW, (view) => view.textContent ?? "");
}

async function chosen(page: Page, button: string, choice: string): Promise<void> {
  await page.locator(`${VIEW} ${button}`).click();
  await page.locator(`[data-choice="${choice}"]`).click();
}

async function madeEvidence(page: Page): Promise<void> {
  await chosen(page, "[data-evidence-make]", "md");
  await page.waitForFunction(() => document.querySelector("[data-evidence-make]")?.textContent?.startsWith("Make it again"));
}

async function rendersEnd(page: Page): Promise<void> {
  await page.waitForSelector(`${VIEW} [data-render-progress]`);
  await page.waitForSelector(`${VIEW} [data-render-progress]`, { hidden: true, timeout: 4 * RENDERING });
}

async function saved(directory: string, name: string): Promise<Buffer> {
  for (let tries = 0; tries < 100; tries += 1) {
    if (readdirSync(directory).includes(name)) return readFileSync(join(directory, name));
    await new Promise((done) => setTimeout(done, 100));
  }
  throw new Error(`${name} was never saved`);
}

describe("the output steps' writes, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let downloads: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: `#/drafts/${SURVEY}?step=evidence-sidecar&pane=draft` });
    page = app.page;
    downloads = mkdtempSync(join(tmpdir(), "webapp-downloads-"));
    await page.waitForSelector(CARD);
  });

  afterAll(async () => {
    await app?.close();
    rmSync(downloads, { recursive: true, force: true });
  });

  it("makes the evidence file from its card on Render, views it, and offers it through the token, never the static mount", async () => {
    expect(await page.$eval(CARD, (card) => card.textContent)).toContain("do not publish it");
    await madeEvidence(page);
    await page.locator(`${CARD} [aria-label="View survey.evidence.md"]`).click();
    await page.waitForSelector(`${VIEW} [data-output-viewer] blockquote`);
    expect(await page.$eval(`${VIEW} [data-output-viewer]`, (found) => found.textContent)).toContain("a twin that knows it is stale must say so on every read");
    app.expected.push(`404 /${EVIDENCE}`);
    const statics = await page.evaluate(async (path) => (await fetch(`/${path}`)).status, EVIDENCE);
    expect(statics).toBe(404);
    expect(app.problems).toEqual([]);
  });

  it.skipIf(FIREFOX)("saves the downloaded file byte for byte with no CSP refusal (V3)", async () => {
    const client = await app.browser.target().createCDPSession();
    await client.send("Browser.setDownloadBehavior", {
      behavior: "allow",
      downloadPath: downloads,
      browserContextId: page.browserContext().id,
    });
    await page.locator(`${VIEW} [aria-label="Download survey.evidence.md"]`).click();
    expect(await saved(downloads, "survey.evidence.md")).toEqual(readFileSync(join(app.project, EVIDENCE)));
    expect(app.problems).toEqual([]);
  });

  it("opens Render on its files and status, flags a draft saved since, and views the Markdown and the PDF without a CSP refusal", async () => {
    const draft = join(app.project, "content/drafts", `${SURVEY}.md`);
    const later = new Date(Date.now() + 60_000);
    utimesSync(draft, later, later);
    await page.reload();
    await page.waitForSelector("[data-step-view] button");
    await at(page, "render");
    await page.waitForFunction(() => document.querySelector("[data-render-status]")?.textContent?.includes("Draft changed since last render."));
    expect(await page.$eval('nav[aria-label="Draft steps"] [data-step-id="render"]', (found) => found.textContent ?? "")).toContain("out of date");
    expect(await page.$eval(`${VIEW} [data-card="pdf"]`, (found) => found.textContent ?? "")).toContain("old");
    await page.locator(`${VIEW} [aria-label="View survey.md"]`).click();
    await page.waitForSelector(`${VIEW} [data-output-viewer] [data-read] h1, ${VIEW} [data-output-viewer] [data-read] h2`);
    await page.locator(`${VIEW} [aria-label="View survey.pdf"]`).click();
    await page.waitForSelector(`${VIEW} [data-output-viewer] [data-page]`, { timeout: 30_000 });
    await page.waitForFunction(() => (document.querySelector("[data-output-viewer] canvas") as HTMLCanvasElement).height > 300);
    expect(await page.$eval(`${VIEW} [data-output-viewer] [data-page]`, (found) => found.textContent ?? "")).toMatch(/^1 \/ \d+$/);
    await page.locator(`${VIEW} [aria-label="Next page"]`).click();
    await page.waitForFunction(() => document.querySelector("[data-output-viewer] [data-page]")?.textContent?.startsWith("2 /"));
    expect(app.problems).toEqual([]);
  });

  it("selects the text of a line dragged over in the PDF", async () => {
    await page.locator(`${VIEW} [aria-label="Previous page"]`).click();
    await page.waitForFunction(() => document.querySelector("[data-output-viewer] [data-page]")?.textContent?.startsWith("1 /"));
    const [line] = await linesOf(page, "[data-output-viewer]");
    const chosen = await drag(page, line!);
    expect(chosen.length).toBeGreaterThan(line!.words.length / 2);
    expect(line!.words.replace(/\s+/g, " ")).toContain(chosen);
    expect(app.problems).toEqual([]);
  });

  it("renders every file with the defaults, and from the form, which closes, each file made or the core's reason given", { timeout: 8 * RENDERING }, async () => {
    await at(page, "render");
    for (const way of ["defaults", "customize"]) {
      await chosen(page, "[data-rerender]", way);
      if (way === "customize") {
        await page.locator(`${VIEW} [data-field="margin"] input`).fill("2cm");
        await page.locator(`${VIEW} [data-render-form] button[type=submit]`).click();
      }
      await page.waitForSelector(`${VIEW} [data-render-progress]`);
      expect(await page.$(`${VIEW} [data-render-form]`)).toBeNull();
      expect(await page.$$eval("[data-pill]", (found) => found.map((pill) => pill.getAttribute("data-pill")))).toEqual(["md", "tex", "pdf", "docx"]);
      await rendersEnd(page);
      const failed = await page.$$eval("[data-failed-format]", (found) => found.map((each) => ({ format: each.getAttribute("data-failed-format"), text: each.textContent ?? "" })));
      for (const each of failed) expect(each.text.length).toBeGreaterThan("✗ Markdown".length);
      if (!failed.some((each) => each.format === "tex")) {
        await page.locator(`${VIEW} [aria-label="View survey.tex"]`).click();
        await page.waitForSelector(`${VIEW} [data-output-viewer] [data-tex-read]`);
      }
    }
    const refused = /422: .*\/api\/draft\/render$|status of 422/;
    expect(app.problems.filter((problem) => !refused.test(problem))).toEqual([]);
    app.problems.length = 0;
  });

  it("brings the form back at the field the server refuses, with what was typed", async () => {
    await at(page, "render");
    const failures = () => page.$$eval("[data-failed-format]", (found) => found.map((each) => each.textContent));
    const before = await failures();
    await chosen(page, "[data-rerender]", "customize");
    await page.locator(`${VIEW} [data-field="csl"] input`).fill("../../mine.csl");
    await page.locator(`${VIEW} [data-render-form] button[type=submit]`).click();
    await page.waitForSelector(`${VIEW} [data-field="csl"] [role="alert"]`);
    expect(await page.$eval(`${VIEW} [data-field="csl"] input`, (input) => [(input as HTMLInputElement).value, document.activeElement === input])).toEqual(["../../mine.csl", true]);
    expect(await failures()).toEqual(before);
    await page.locator(`${VIEW} [data-field="csl"] input`).fill("nowhere.csl");
    await page.locator(`${VIEW} [data-render-form] button[type=submit]`).click();
    await page.waitForFunction((view) => document.querySelector(`${view} [data-field="csl"] [role="alert"]`)?.textContent === "`csl` names no file: nowhere.csl.", {}, VIEW);
    await page.locator(`${VIEW} [data-render-cancel]`).click();
    app.problems.length = 0;
  });

  it("opens the rendered files although the kept evidence cannot be read", async () => {
    const kept = join(app.project, "content/dossiers", SURVEY, "evidence.md");
    const words = readFileSync(kept);
    writeFileSync(kept, Buffer.concat([words, Buffer.from([0xe9])]));
    await page.reload();
    await at(page, "render");
    await page.waitForSelector(`${VIEW} [data-evidence-problem]`);
    expect(await page.$eval(`${VIEW} [data-evidence-problem]`, (found) => found.textContent)).toContain("evidence.md is not UTF-8 text (byte 0xe9");
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator(`${VIEW} [aria-label="View survey.md"]`).click();
    await page.waitForSelector(`${VIEW} [data-output-viewer] [data-read]`);
    if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT as `${string}.png` });
    writeFileSync(kept, words);
    await page.reload();
    await page.waitForSelector(`${VIEW} [data-evidence-make]`);
    app.problems.length = 0;
  });

  // Recheck is not clicked here: on a fresh copy its refresh of `review support` loads the
  // entailment model, which the CLI does too, and that can take minutes; vitest covers what it sends.
  it("reruns the agenda, shows the filed report, and draws Recheck once one is filed", { timeout: RENDERING + 10_000 }, async () => {
    expect(await wrote(page, "report", "POST /api/review/agenda")).toContain("survey.agenda.md");
    await page.waitForSelector(`${VIEW} [data-run-file] pre`);
    await page.waitForSelector(`${VIEW} [data-run="POST /api/review/agenda/baseline"]`);
    expect(await page.$eval(`${VIEW} [aria-label="Filed agenda"]`, (found) => found.textContent ?? "")).toMatch(/Filed \d{4}-/);
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation with a result open in the %s theme", async (theme) => {
    await atWidth(page, 1440, "wide");
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await page.waitForSelector("[data-step-view] button");
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await at(page, "render");
      await page.locator(`${CARD} [aria-label="View survey.evidence.md"]`).click();
      await page.waitForSelector(`${VIEW} [data-output-viewer] blockquote`);
      expect(await seriousViolations(page)).toEqual([]);
      await chosen(page, "[data-rerender]", "customize");
      await page.waitForSelector(`${VIEW} [data-render-form] [data-field]`);
      expect(await seriousViolations(page)).toEqual([]);
      await page.locator(`${VIEW} [data-rerender]`).click();
      await page.waitForSelector("[data-choice]");
      expect(await seriousViolations(page)).toEqual([]);
      await page.keyboard.press("Escape");
    }
  });
});
