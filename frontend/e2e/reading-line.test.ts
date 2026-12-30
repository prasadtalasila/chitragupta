import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { SURVEY } from "./docs-shots";
import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";
import { cliJson, smallTargets } from "./reads";

const WAIT = { timeout: 60_000 };
const EDIT = "#/drafts/dt-overview/survey?mode=edit";
const CHECKS = "#/drafts/dt-overview/survey?step=checks&check=reader";
const HANDOFF = "content/dossiers/dt-overview/survey/reader.json";
const REPORT = "content/review/dt-overview/survey.reader.json";
const LINE = "[data-reading]";
const CARD = "[data-edit-side] [data-reader-card]";
const READS = `python -m chitragupta.review reader ${SURVEY} --card ece`;
const TRUST = "Trust is behavioural as much as technical.";
const FINDINGS = [
  { kind: "wording", term: "autoencoder", quote: "corruption that made the autoencoder miss the slowest drift entirely", rule: "Explain at first use: autoencoder", why: "New to this reader.", fix: "the autoencoder, a network trained to copy its input," },
  { kind: "wording", quote: TRUST, why: "Whose trust is not said.", fix: "An operator's trust is behavioural as much as technical." },
];

interface Report {
  findings: { quote: string }[];
  states: { card: string; why: string | null }[];
}

const says = (page: Page) => page.$eval(`${LINE} span`, (found) => found.textContent!);
const lineIs = (page: Page, state: string) => page.waitForSelector(`[data-reading][data-state="${state}"]`, WAIT);
const report = (app: App) => cliJson<Report>(app.project, ["chitragupta.review", "reader", SURVEY]);

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready, WAIT);
}

async function send(page: Page): Promise<void> {
  await page.waitForFunction(() => !document.querySelector("#agent-prompt")!.closest("[inert]"), WAIT);
  await page.focus("#agent-prompt");
  await page.keyboard.down("Control");
  await page.keyboard.press("Enter");
  await page.keyboard.up("Control");
}

// From the form to the running reading: what a person does.
async function read(page: Page, more = ""): Promise<void> {
  await go(page, EDIT, "[data-edit-side] [data-read-as]:not(:disabled)");
  await page.locator("[data-edit-side] [data-read-as]").click();
  await page.waitForSelector('[data-read-as-card] option[value="ece"]', WAIT);
  await page.select("[data-read-as-card]", "ece");
  await page.locator("[data-read-as-add]:not(:disabled)").click();
  await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement).value.includes("Card: ece"), WAIT);
  if (more) {
    await page.$eval("#agent-prompt", (box, words) => {
      (box as HTMLTextAreaElement).value += words;
      box.dispatchEvent(new Event("input"));
    }, more);
  }
  await send(page);
  await lineIs(page, "reading");
}

async function typeInto(page: Page, words: string): Promise<void> {
  await page.click("[data-edit-side] .cm-content");
  await page.keyboard.down("Control");
  await page.keyboard.press("Home");
  await page.keyboard.up("Control");
  await page.keyboard.press("End");
  await page.keyboard.type(words);
}

describe("a reading while the person goes on editing, by a stand-in agent that runs the real commands", () => {
  let app: App;
  let page: Page;
  const scratch = mkdtempSync(join(tmpdir(), "reading-steps-"));
  const plan = join(scratch, "steps.json");

  // What the stand-in does for the next request: its reader works for `pause` seconds, in the open.
  function plans(pause: number, more: object[] = [], given: object[] = FINDINGS): void {
    const by = { agent: "reader-1" };
    const bash = (command: string) => ({ tool: "Bash", input: { command, description: "d" }, run: 1, raw: true, ...by });
    const content = JSON.stringify({ card: "ece", section: null, as_read: spawned.mark, findings: given });
    writeFileSync(plan, JSON.stringify([bash(`${READS} --brief`), { text: "reading ".repeat(pause * 4), chunks: pause * 4, delay: 0.25 }, { tool: "Write", input: { file_path: join(app.project, HANDOFF), content }, apply: true, ...by }, ...more, bash(READS)]));
  }
  const spawned = { mark: "" };

  beforeAll(async () => {
    process.env.FAKE_CLAUDE_STEPS = plan;
    writeFileSync(plan, "[]");
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"], start: EDIT });
    page = app.page;
    await page.waitForSelector("[data-edit-side] .cm-content", WAIT);
    spawned.mark = /Text as read: ([0-9a-f]{12})/.exec(cliJson<{ text: string }>(app.project, ["chitragupta.review", "reader", SURVEY, "--card", "ece", "--brief"]).text)![1]!;
  });

  afterAll(async () => {
    delete process.env.FAKE_CLAUDE_STEPS;
    rmSync(scratch, { recursive: true, force: true });
    await app?.close();
  });

  it("starts from the form with nothing handed over, and says so beside the draft and on Checks", async () => {
    expect(await page.$(LINE)).toBeNull();
    plans(20);
    await read(page);
    expect(await says(page)).toMatch(/^Reading as ECE, started \d\d:\d\d\. You can keep editing\. If you change a sentence before it is done, a finding about it will not show\.$/);
    expect([await page.$("[data-held]"), await page.$eval("[data-agent-grant]", (found) => found.textContent!.trim())]).toEqual([null, "Reads only"]);
    await go(page, CHECKS, `[data-check-detail] ${LINE}`);
    await go(page, EDIT.replace("edit", "read"), LINE);
  });

  it("comes back when the page is loaded again, with the time it began", async () => {
    const before = await says(page);
    await page.reload();
    await lineIs(page, "reading");
    expect(await says(page)).toBe(before);
  });

  it.each([[1440, "wide"], [375, "narrow"]] as const)("has no serious axe-core violation in either theme at %i px, no sideways scroll, and on a phone 44px controls", async (width, tier) => {
    await atWidth(page, width, tier);
    await go(page, EDIT, LINE);
    for (const theme of ["dark", "light"]) {
      await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
      expect(await seriousViolations(page), theme).toEqual([]);
      expect(await hasHorizontalScroll(page), theme).toBe(false);
      if (tier === "narrow") expect(await smallTargets(page, LINE)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
  });

  it("lets the person edit and save meanwhile, and shows no finding on the sentence they changed", async () => {
    await go(page, EDIT, "[data-edit-side] .cm-content");
    const path = join(app.project, SURVEY);
    await typeInto(page, " edited");
    await page.locator("[data-editor-save]:not(:disabled)").click();
    await textOf(page, "[data-edit-side]", "Saved on disk");
    // The sentence the second finding is on, changed as another editor would.
    writeFileSync(path, readFileSync(path, "utf8").replace(TRUST, "Trust is a habit."));
    await page.reload();
    await lineIs(page, "reading");
    await lineIs(page, "done");
    expect(await says(page)).toBe("Reading as ECE: Saved: 1 wording, 0 corrections. The draft changed since.");
    const { findings, states } = report(app);
    expect(findings.map((found) => found.quote)).toEqual([FINDINGS[0]!.quote]);
    expect(states).toEqual([expect.objectContaining({ card: "ece", why: "draft" })]);
    await page.waitForSelector(CARD, WAIT);
    await textOf(page, "[data-cards-status]", "the draft changed since");
    expect(existsSync(join(app.project, HANDOFF))).toBe(false);
    await page.locator("[data-reading-findings]").click();
    await page.waitForSelector("[data-check-detail] [data-finding]", WAIT);
    await go(page, EDIT, LINE);
    await page.locator(`${LINE} button`).click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, LINE);
  });

  it("asks before it saves a report whose reading nobody began in sight", async () => {
    const before = readFileSync(join(app.project, REPORT), "utf8");
    plans(1);
    const [, , ...unseen] = JSON.parse(readFileSync(plan, "utf8")) as object[];
    writeFileSync(plan, JSON.stringify(unseen));
    await page.type("#agent-prompt", "Save it.");
    await send(page);
    await textOf(page, "#approval-why", `The draft: \`${SURVEY}\`. The card: \`ece\`.`);
    expect(await page.$(LINE)).toBeNull();
    await page.locator("[role=alertdialog] button::-p-text(Deny)").click();
    await textOf(page, "#approval-subject", "--card ece");
    await page.locator("[role=alertdialog] button::-p-text(Deny)").click();
    await page.waitForFunction(() => !document.querySelector("[role=alertdialog]"), WAIT);
    expect(readFileSync(join(app.project, REPORT), "utf8")).toBe(before);
  });

  it("cancels a reading at once, saves nothing, and leaves the earlier report as it was", async () => {
    const before = readFileSync(join(app.project, REPORT), "utf8");
    plans(30);
    await read(page);
    await page.locator(`${LINE} button`).click();
    await lineIs(page, "cancelled");
    expect(await says(page)).toBe("Reading as ECE: Cancelled. Nothing was saved.");
    expect(readFileSync(join(app.project, REPORT), "utf8")).toBe(before);
    expect(existsSync(join(app.project, HANDOFF))).toBe(false);
    await page.waitForFunction(() => !document.querySelector("[data-agent-stop]"), WAIT);
  });

  it("asks before it stops a request that holds more, and goes on when told to", async () => {
    plans(30, [{ text: "x" }]);
    await read(page, "\nThen fix the first finding.");
    await page.locator(`${LINE} button`).click();
    await textOf(page, "[data-reading-more]", "This stops your whole request.");
    await page.locator(`${LINE} button::-p-text(Keep it)`).click();
    await page.waitForFunction(() => !document.querySelector("[data-reading-more]"), WAIT);
    await page.locator(`${LINE} button`).click();
    await page.locator(`${LINE} button::-p-text(Stop it all)`).click();
    await lineIs(page, "cancelled");
  });

  it("says why nothing was saved when every finding was left out", async () => {
    plans(1, [], [{ kind: "wording", quote: "Words the draft does not hold.", why: "x", fix: "y" }]);
    await read(page);
    await lineIs(page, "failed");
    expect(await says(page)).toBe("Reading as ECE: Nothing was saved: Every finding given was left out.");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
