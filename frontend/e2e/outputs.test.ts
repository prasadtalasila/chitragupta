import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, FIREFOX, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const OPEN = '[role="dialog"][data-state="open"]';
const EVIDENCE = "content/rendered/dt-overview/survey.evidence.md";

// A PDF render compiles with LuaLaTeX, which takes a while.
const RENDERING = 180_000;

async function wrote(page: Page, action: string): Promise<string> {
  await page.locator(`[data-pane="step"] [data-action="${action}"]`).click();
  await page.waitForSelector(`${OPEN} [aria-label="Files written"], ${OPEN} [role="alert"]`, { timeout: RENDERING });
  return page.$eval(OPEN, (dialog) => dialog.textContent ?? "");
}

async function closeSheet(page: Page): Promise<void> {
  await page.keyboard.press("Escape");
  await page.waitForFunction((open) => !document.querySelector(open), {}, OPEN);
}

async function saved(directory: string, name: string): Promise<Buffer> {
  for (let tries = 0; tries < 100; tries += 1) {
    if (readdirSync(directory).includes(name)) return readFileSync(join(directory, name));
    await new Promise((done) => setTimeout(done, 100));
  }
  throw new Error(`${name} was never saved`);
}

describe("the output step's writes, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let downloads: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: `#/draft/${SURVEY}?step=output` });
    page = app.page;
    downloads = mkdtempSync(join(tmpdir(), "webapp-downloads-"));
    await page.waitForSelector('[data-pane="step"] [data-action="evidence"]');
  });

  afterAll(async () => {
    await app?.close();
    rmSync(downloads, { recursive: true, force: true });
  });

  it("writes the evidence sidecar and offers it through the token, never the static mount", async () => {
    expect(await wrote(page, "evidence")).toContain("survey.evidence.md");
    app.expected.push(`404 /${EVIDENCE}`);
    const statics = await page.evaluate(async (path) => (await fetch(`/${path}`)).status, EVIDENCE);
    expect(statics).toBe(404);
    await closeSheet(page);
    expect(app.problems).toEqual([]);
  });

  it.skipIf(FIREFOX)("saves the downloaded file byte for byte with no CSP refusal (V3)", async () => {
    const client = await app.browser.target().createCDPSession();
    await client.send("Browser.setDownloadBehavior", {
      behavior: "allow",
      downloadPath: downloads,
      browserContextId: page.browserContext().id,
    });
    await wrote(page, "evidence");
    await page.locator(`${OPEN} [aria-label="Download survey.evidence.md"]`).click();
    expect(await saved(downloads, "survey.evidence.md")).toEqual(readFileSync(join(app.project, EVIDENCE)));
    await closeSheet(page);
    expect(app.problems).toEqual([]);
  });

  it("renders the draft, or says the core's refusal: the gate, or no pandoc or LuaLaTeX", { timeout: RENDERING + 10_000 }, async () => {
    const said = await wrote(page, "render");
    if (said.includes("survey.pdf")) expect(await page.$(`${OPEN} [aria-label="Open survey.pdf"]`)).not.toBeNull();
    else expect(await page.$eval(`${OPEN} [role="alert"]`, (alert) => alert.textContent ?? "")).not.toBe("");
    await closeSheet(page);
  });

  // Recheck agenda is not clicked here: on a fresh copy its refresh of `review support` loads the
  // entailment model, which the CLI does too, and that can take minutes; vitest covers what it sends.
  it("reruns the agenda, the Check stage counts the refreshed agenda, and Recheck agenda is drawn", { timeout: RENDERING + 10_000 }, async () => {
    await page.evaluate((hash) => (location.hash = hash), `#/draft/${SURVEY}?step=check`);
    await page.waitForSelector('[data-pane="step"] [data-action="rerun-agenda"]');
    expect(await wrote(page, "rerun-agenda")).toContain("survey.agenda.md");
    await closeSheet(page);
    const summary = await page.$eval("[data-check-summary]", (found) => found.textContent ?? "");
    expect(summary).toMatch(/\d+ open in the agenda filed/);
    expect(summary).not.toContain("The draft changed after this agenda was filed.");
    expect(await page.$('[data-pane="step"] [data-action="recheck-agenda"]')).not.toBeNull();
    await page.evaluate((hash) => (location.hash = hash), `#/draft/${SURVEY}?step=output`);
    await page.waitForSelector('[data-pane="step"] [data-action="evidence"]');
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation with a result open in the %s theme", async (theme) => {
    await atWidth(page, 1440, "wide");
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await page.waitForSelector('[data-pane="step"] [data-action="evidence"]');
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      if (tier === "narrow") await page.locator("button::-p-text(Continue)").click();
      await wrote(page, "evidence");
      expect(await seriousViolations(page)).toEqual([]);
      await closeSheet(page);
    }
  });
});
