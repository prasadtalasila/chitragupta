import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, FIREFOX, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const VIEW = "[data-step-view]";
const EVIDENCE = "content/rendered/dt-overview/survey.evidence.md";

// A PDF render compiles with LuaLaTeX, which takes a while.
const RENDERING = 180_000;

async function at(page: Page, step: string): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/draft/${SURVEY}?step=${step}&pane=draft`);
  await page.waitForSelector(`${VIEW}[data-step="${step}"] button`);
}

// A single command's step shows its form; a step with several runs the one its button names.
async function wrote(page: Page, step: string, run?: string): Promise<string> {
  await at(page, step);
  await page.locator(run ? `${VIEW} [data-run="${run}"]` : `${VIEW} [data-run-form] button[type=submit]`).click();
  await page.waitForSelector(`${VIEW} [aria-label="Files written"], ${VIEW} [role="alert"]`, { timeout: RENDERING });
  return page.$eval(VIEW, (view) => view.textContent ?? "");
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
    app = await launch({ sample: true, papers: PAPERS, start: `#/draft/${SURVEY}?step=evidence-sidecar` });
    page = app.page;
    downloads = mkdtempSync(join(tmpdir(), "webapp-downloads-"));
    await page.waitForSelector(`${VIEW} [data-run-form] button[type=submit]`);
  });

  afterAll(async () => {
    await app?.close();
    rmSync(downloads, { recursive: true, force: true });
  });

  it("writes the evidence sidecar, opens it read-only below the row, and offers it through the token, never the static mount", async () => {
    expect(await wrote(page, "evidence-sidecar")).toContain("survey.evidence.md");
    await page.waitForSelector(`${VIEW} [data-run-file] pre`);
    expect(await page.$eval(`${VIEW} [data-run-file] pre`, (found) => found.textContent)).toBe(readFileSync(join(app.project, EVIDENCE), "utf8"));
    expect(await page.$(`${VIEW} [data-run-file] textarea, ${VIEW} [data-run-file] [contenteditable]`)).toBeNull();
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
    await wrote(page, "evidence-sidecar");
    await page.locator(`${VIEW} [aria-label="Download survey.evidence.md"]`).click();
    expect(await saved(downloads, "survey.evidence.md")).toEqual(readFileSync(join(app.project, EVIDENCE)));
    expect(app.problems).toEqual([]);
  });

  it("renders the draft, or says the core's refusal: the gate, or no pandoc or LuaLaTeX", { timeout: RENDERING + 10_000 }, async () => {
    const said = await wrote(page, "render");
    if (said.includes("survey.pdf")) expect(await page.$(`${VIEW} [aria-label="Open survey.pdf"]`)).not.toBeNull();
    else expect(await page.$eval(`${VIEW} [role="alert"]`, (alert) => alert.textContent ?? "")).not.toBe("");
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
      await wrote(page, "evidence-sidecar");
      expect(await seriousViolations(page)).toEqual([]);
    }
  });
});
